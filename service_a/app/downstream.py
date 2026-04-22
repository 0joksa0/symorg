from __future__ import annotations

import time

import httpx

from common.metrics import ServiceMetrics


async def call_service_b(
    client: httpx.AsyncClient,
    metrics: ServiceMetrics,
    base_url: str,
    timeout_s: float,
    request_id: str,
    payload: dict,
) -> tuple[dict, float]:
    started = time.perf_counter()
    status_label = "error"
    try:
        response = await client.post(
            f"{base_url}/internal/work",
            timeout=timeout_s,
            json=payload,
            headers={"X-Request-ID": request_id},
        )
        response.raise_for_status()
        status_label = "ok"
        return response.json(), (time.perf_counter() - started) * 1000.0
    except httpx.TimeoutException as exc:
        metrics.downstream_errors_total.labels(caller="service_a", callee="service_b", error_type="timeout").inc()
        raise exc
    except httpx.HTTPError as exc:
        metrics.downstream_errors_total.labels(caller="service_a", callee="service_b", error_type="http_error").inc()
        raise exc
    finally:
        elapsed = time.perf_counter() - started
        metrics.downstream_calls_total.labels(caller="service_a", callee="service_b", status=status_label).inc()
        metrics.downstream_call_duration_seconds.labels(caller="service_a", callee="service_b", status=status_label).observe(elapsed)
