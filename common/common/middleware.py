"""Reusable FastAPI middleware."""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from .metrics import ServiceMetrics


class HttpMetricsMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, service_name: str, metrics: ServiceMetrics):
        super().__init__(app)
        self._service_name = service_name
        self._metrics = metrics

    async def dispatch(self, request: Request, call_next):
        route = request.url.path
        method = request.method
        self._metrics.in_flight_requests.labels(service=self._service_name, route=route).inc()
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - started
            self._metrics.in_flight_requests.labels(service=self._service_name, route=route).dec()
            self._metrics.http_requests_total.labels(
                service=self._service_name,
                route=route,
                method=method,
                status_code=str(status_code),
            ).inc()
            self._metrics.http_request_duration_seconds.labels(
                service=self._service_name,
                route=route,
                method=method,
                status_code=str(status_code),
            ).observe(duration)
