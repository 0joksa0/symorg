from __future__ import annotations

import asyncio
import os
import time
from datetime import UTC, datetime

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from prometheus_client import make_asgi_app

from common.config import GatewaySettings, load_gateway_settings
from common.logging_utils import configure_logging, log_summary
from common.metrics import ServiceMetrics
from common.middleware import HttpMetricsMiddleware
from common.resource_sampler import ResourceSampler
from common.synthetic_work import run_cpu_and_io
from common.utils import get_request_id, utc_now_iso
from .downstream import call_service_a
from .schemas import ConfigResponse, HealthResponse, ProcessRequest, ProcessResponse
from .trace_exporter import TraceExporter

settings: GatewaySettings = load_gateway_settings()
metrics = ServiceMetrics(settings.service_name)
logger = configure_logging(os.getenv("LOG_LEVEL", "INFO"))
semaphore = asyncio.Semaphore(settings.max_concurrency)
http_client = httpx.AsyncClient()
resource_sampler = ResourceSampler(settings.service_name, metrics, settings.resource_sample_interval_seconds)
trace_exporter = TraceExporter(settings.trace_export_enabled, settings.traces_root)

app = FastAPI(title="gateway", version=settings.version)
app.add_middleware(HttpMetricsMiddleware, service_name=settings.service_name, metrics=metrics)
app.mount("/metrics", make_asgi_app())


def _slots_in_use() -> int:
    return settings.max_concurrency - semaphore._value  # type: ignore[attr-defined]


def _default_meta(payload: ProcessRequest) -> tuple[str, str, str, str]:
    scenario_tag = payload.scenario_tag or "default"
    experiment_id = payload.experiment_id or "exp-local"
    load_profile = payload.load_profile or "steady"
    run_id = payload.run_id or datetime.now(UTC).strftime("run_%Y%m%d_%H%M%S")
    return scenario_tag, experiment_id, load_profile, run_id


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


@app.post("/api/process", response_model=ProcessResponse)
async def process(payload: ProcessRequest, request: Request, x_request_id: str | None = Header(default=None)) -> dict:
    route = "/api/process"
    method = request.method
    request_id = get_request_id(x_request_id)
    scenario_tag, experiment_id, load_profile, run_id = _default_meta(payload)

    arrival_ts = utc_now_iso()
    handler_started = time.perf_counter()

    queue_started = time.perf_counter()
    await semaphore.acquire()
    queue_wait_s = time.perf_counter() - queue_started
    queue_wait_ms = queue_wait_s * 1000.0
    metrics.request_queue_wait_seconds.labels(service=settings.service_name, route=route).observe(queue_wait_s)
    metrics.worker_slots_in_use.labels(service=settings.service_name).set(_slots_in_use())
    busy_started = time.perf_counter()

    status_code = 200
    downstream_ms = 0.0
    service_a_payload: dict = {}
    local_pre_ms = 0.0
    local_post_ms = 0.0

    try:
        local_pre_ms = await run_cpu_and_io(
            settings.local_pre_cpu_ms,
            settings.local_pre_io_ms,
            jitter=payload.jitter,
            work_units=payload.work_units,
        )

        service_a_payload, downstream_ms = await call_service_a(
            client=http_client,
            metrics=metrics,
            base_url=settings.service_a_url,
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

        local_post_ms = await run_cpu_and_io(
            settings.local_post_cpu_ms,
            settings.local_post_io_ms,
            jitter=payload.jitter,
            work_units=payload.work_units,
        )

    except httpx.TimeoutException as exc:
        status_code = 504
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="downstream_timeout").inc()
        raise HTTPException(status_code=504, detail=f"service_a timeout: {exc}")
    except httpx.HTTPError as exc:
        status_code = 502
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="downstream_http_error").inc()
        raise HTTPException(status_code=502, detail=f"service_a error: {exc}")
    except Exception as exc:  # noqa: BLE001
        status_code = 500
        metrics.app_errors_total.labels(service=settings.service_name, route=route, error_type="internal_error").inc()
        raise HTTPException(status_code=500, detail=f"gateway error: {exc}")
    finally:
        total_s = time.perf_counter() - handler_started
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

    response = ProcessResponse(
        request_id=request_id,
        status="ok",
        total_duration_ms=round(total_ms, 3),
        gateway_queue_wait_ms=round(queue_wait_ms, 3),
        gateway_local_pre_ms=round(local_pre_ms, 3),
        gateway_downstream_ms=round(downstream_ms, 3),
        gateway_local_post_ms=round(local_post_ms, 3),
        gateway_local_time_ms=round(local_pre_ms + local_post_ms, 3),
        downstream_time_ms=round(downstream_ms, 3),
        scenario_tag=scenario_tag,
        experiment_id=experiment_id,
        load_profile=load_profile,
        run_id=run_id,
        timestamps={
            "arrival": arrival_ts,
            "finished": utc_now_iso(),
        },
        service_a_breakdown=service_a_payload,
    )

    await trace_exporter.export(
        scenario_tag,
        {
            "request_id": request_id,
            "experiment_id": experiment_id,
            "scenario_tag": scenario_tag,
            "arrival_timestamp": arrival_ts,
            "gateway_total_ms": response.total_duration_ms,
            "gateway_queue_wait_ms": response.gateway_queue_wait_ms,
            "gateway_local_pre_ms": response.gateway_local_pre_ms,
            "gateway_downstream_ms": response.gateway_downstream_ms,
            "gateway_local_post_ms": response.gateway_local_post_ms,
            "service_a_total_ms": service_a_payload.get("service_a_total_ms", 0.0),
            "service_a_queue_wait_ms": service_a_payload.get("service_a_queue_wait_ms", 0.0),
            "service_a_local_pre_ms": service_a_payload.get("service_a_local_pre_ms", 0.0),
            "service_a_downstream_ms": service_a_payload.get("service_a_downstream_ms", 0.0),
            "service_a_local_post_ms": service_a_payload.get("service_a_local_post_ms", 0.0),
            "service_b_total_ms": service_a_payload.get("service_b", {}).get("service_b_total_ms", 0.0),
            "service_b_queue_wait_ms": service_a_payload.get("service_b", {}).get("service_b_queue_wait_ms", 0.0),
            "service_b_service_ms": service_a_payload.get("service_b", {}).get("service_b_service_ms", 0.0),
            "final_status_code": 200,
        },
    )

    return response.model_dump()
