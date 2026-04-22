from __future__ import annotations

import asyncio
import os
import time

from fastapi import FastAPI, Header, HTTPException, Request
from prometheus_client import make_asgi_app

from common.config import ServiceBSettings, load_service_b_settings
from common.logging_utils import configure_logging, log_summary
from common.metrics import ServiceMetrics
from common.middleware import HttpMetricsMiddleware
from common.resource_sampler import ResourceSampler
from common.synthetic_work import run_cpu_and_io
from common.utils import get_request_id, utc_now_iso
from .schemas import ConfigResponse, HealthResponse, WorkRequest, WorkResponse

settings: ServiceBSettings = load_service_b_settings()
metrics = ServiceMetrics(settings.service_name)
logger = configure_logging(os.getenv("LOG_LEVEL", "INFO"))
semaphore = asyncio.Semaphore(settings.max_concurrency)
resource_sampler = ResourceSampler(settings.service_name, metrics, settings.resource_sample_interval_seconds)

app = FastAPI(title="service_b", version=settings.version)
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
        "service_b_cpu_ms": settings.service_b_cpu_ms,
        "service_b_io_ms": settings.service_b_io_ms,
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

    service_ms = 0.0
    status_code = 200

    try:
        service_ms = await run_cpu_and_io(
            settings.service_b_cpu_ms,
            settings.service_b_io_ms,
            jitter=payload.jitter,
            work_units=payload.work_units,
        )
    except Exception as exc:  # noqa: BLE001
        status_code = 500
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="internal_error").inc()
        raise HTTPException(status_code=500, detail=f"service_b internal error: {exc}")
    finally:
        total_s = time.perf_counter() - started
        total_ms = total_s * 1000.0
        metrics.local_service_time_seconds.labels(service=settings.service_name, route=route).observe(service_ms / 1000.0)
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
            "local_service_ms": round(service_ms, 3),
            "downstream_ms": 0.0,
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
        service_b_queue_wait_ms=round(queue_wait_ms, 3),
        service_b_service_ms=round(service_ms, 3),
        service_b_total_ms=round(total_ms, 3),
    )
    return response.model_dump()
