from __future__ import annotations

import asyncio
import os
import time

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from prometheus_client import make_asgi_app

from common.config import ServiceASettings, load_service_a_settings
from common.logging_utils import configure_logging, log_summary
from common.metrics import ServiceMetrics
from common.middleware import HttpMetricsMiddleware
from common.resource_sampler import ResourceSampler
from common.synthetic_work import run_cpu_and_io
from common.utils import get_request_id, utc_now_iso
from .downstream import call_service_b
from .schemas import ConfigResponse, HealthResponse, WorkRequest, WorkResponse

settings: ServiceASettings = load_service_a_settings()
metrics = ServiceMetrics(settings.service_name)
logger = configure_logging(os.getenv("LOG_LEVEL", "INFO"))
semaphore = asyncio.Semaphore(settings.max_concurrency)
http_client = httpx.AsyncClient()
resource_sampler = ResourceSampler(settings.service_name, metrics, settings.resource_sample_interval_seconds)
SERVICE_B_VISIT_COUNT = 2

app = FastAPI(title="service_a", version=settings.version)
app.add_middleware(HttpMetricsMiddleware, service_name=settings.service_name, metrics=metrics)
app.mount("/metrics", make_asgi_app())


def _slots_in_use() -> int:
    return settings.max_concurrency - semaphore._value  # type: ignore[attr-defined]


@app.on_event("startup")
async def startup_event() -> None:
    await resource_sampler.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await resource_sampler.stop()
    await http_client.aclose()


@app.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse(service=settings.service_name, timestamp=utc_now_iso(), version=settings.version)


@app.get("/debug/config", response_model=ConfigResponse)
async def debug_config() -> dict:
    data = settings.to_debug_dict()
    return {
        "service_name": data["service_name"],
        "version": data["version"],
        "hostname": data["hostname"],
        "python_version": data["python_version"],
        "max_concurrency": data["max_concurrency"],
        "local_pre_cpu_ms": data["local_pre_cpu_ms"],
        "local_pre_io_ms": data["local_pre_io_ms"],
        "local_post_cpu_ms": data["local_post_cpu_ms"],
        "local_post_io_ms": data["local_post_io_ms"],
        "downstream_timeout_seconds": settings.downstream_timeout_seconds,
    }


@app.post("/internal/work", response_model=WorkResponse)
async def work(payload: WorkRequest, request: Request, x_request_id: str | None = Header(default=None)) -> dict:
    route = "/internal/work"
    method = request.method
    request_id = get_request_id(x_request_id)
    scenario_tag = payload.scenario_tag or "default"
    experiment_id = payload.experiment_id or "exp-local"
    load_profile = payload.load_profile or "steady"
    run_id = payload.run_id or "run-unknown"

    started = time.perf_counter()
    queue_started = time.perf_counter()
    await semaphore.acquire()
    queue_wait_s = time.perf_counter() - queue_started
    queue_wait_ms = queue_wait_s * 1000.0
    metrics.request_queue_wait_seconds.labels(service=settings.service_name, route=route).observe(queue_wait_s)
    metrics.worker_slots_in_use.labels(service=settings.service_name).set(_slots_in_use())
    busy_started = time.perf_counter()

    status_code = 200
    service_b_payload: dict = {}
    service_b_calls: list[dict] = []
    local_pre_ms = 0.0
    local_post_ms = 0.0
    downstream_ms = 0.0

    try:
        local_pre_ms = await run_cpu_and_io(
            settings.local_pre_cpu_ms,
            settings.local_pre_io_ms,
            jitter=payload.jitter,
            work_units=payload.work_units,
        )

        for _ in range(SERVICE_B_VISIT_COUNT):
            service_b_payload, service_b_downstream_ms = await call_service_b(
                client=http_client,
                metrics=metrics,
                base_url=settings.service_b_url,
                timeout_s=settings.downstream_timeout_seconds,
                request_id=request_id,
                payload={
                    "request_size": payload.request_size,
                    "work_units": payload.work_units,
                    "jitter": payload.jitter,
                    "scenario_tag": scenario_tag,
                    "experiment_id": experiment_id,
                    "load_profile": load_profile,
                    "run_id": run_id,
                },
            )
            service_b_calls.append(service_b_payload)
            downstream_ms += service_b_downstream_ms

        service_b_payload = {
            "service_b_visit_count": SERVICE_B_VISIT_COUNT,
            "service_b_queue_wait_ms": round(
                sum(call.get("service_b_queue_wait_ms", 0.0) for call in service_b_calls),
                3,
            ),
            "service_b_service_ms": round(
                sum(call.get("service_b_service_ms", 0.0) for call in service_b_calls),
                3,
            ),
            "service_b_total_ms": round(
                sum(call.get("service_b_total_ms", 0.0) for call in service_b_calls),
                3,
            ),
        }

        local_post_ms = await run_cpu_and_io(
            settings.local_post_cpu_ms,
            settings.local_post_io_ms,
            jitter=payload.jitter,
            work_units=payload.work_units,
        )

    except httpx.TimeoutException as exc:
        status_code = 504
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="downstream_timeout").inc()
        raise HTTPException(status_code=504, detail=f"service_b timeout: {exc}")
    except httpx.HTTPError as exc:
        status_code = 502
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="downstream_http_error").inc()
        raise HTTPException(status_code=502, detail=f"service_b http error: {exc}")
    except Exception as exc:  # noqa: BLE001
        status_code = 500
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="internal_error").inc()
        raise HTTPException(status_code=500, detail=f"service_a internal error: {exc}")
    finally:
        total_s = time.perf_counter() - started
        total_ms = total_s * 1000.0
        local_service_ms = local_pre_ms + local_post_ms
        metrics.local_service_time_seconds.labels(service=settings.service_name, route=route).observe(local_service_ms / 1000.0)
        metrics.end_to_end_handler_time_seconds.labels(service=settings.service_name, route=route).observe(total_s)
        busy_seconds = time.perf_counter() - busy_started
        metrics.worker_busy_seconds_total.labels(service=settings.service_name).inc(busy_seconds)
        semaphore.release()
        metrics.worker_slots_in_use.labels(service=settings.service_name).set(_slots_in_use())

        summary_payload = {
            "service_name": settings.service_name,
            "request_id": request_id,
            "route": route,
            "method": method,
            "status_code": status_code,
            "queue_wait_ms": round(queue_wait_ms, 3),
            "local_service_ms": round(local_service_ms, 3),
            "downstream_ms": round(downstream_ms, 3),
            "total_ms": round(total_ms, 3),
            "worker_slots_in_use": _slots_in_use(),
            "scenario_tag": scenario_tag,
            "experiment_id": experiment_id,
            "load_profile": load_profile,
            "run_id": run_id,
            "error_message": None if status_code < 400 else "request failed",
        }
        log_summary(logger, summary_payload)

    response = WorkResponse(
        request_id=request_id,
        service_a_queue_wait_ms=round(queue_wait_ms, 3),
        service_a_local_pre_ms=round(local_pre_ms, 3),
        service_a_downstream_ms=round(downstream_ms, 3),
        service_a_local_post_ms=round(local_post_ms, 3),
        service_a_total_ms=round(total_ms, 3),
        service_b=service_b_payload,
        service_b_calls=service_b_calls,
    )
    return response.model_dump()
