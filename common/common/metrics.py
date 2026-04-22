"""Prometheus metrics primitives."""

from __future__ import annotations

from dataclasses import dataclass

from prometheus_client import GC_COLLECTOR, PLATFORM_COLLECTOR, PROCESS_COLLECTOR, REGISTRY, Counter, Gauge, Histogram

from .constants import LATENCY_BUCKETS


@dataclass
class ServiceMetrics:
    service_name: str

    def __post_init__(self) -> None:
        # Remove default collectors so we can expose custom process_* metrics
        # with the same names and explicit service labels.
        for collector in (PROCESS_COLLECTOR, PLATFORM_COLLECTOR, GC_COLLECTOR):
            try:
                REGISTRY.unregister(collector)
            except KeyError:
                pass

        self.http_requests_total = Counter(
            "http_requests_total",
            "Total HTTP requests",
            ["service", "route", "method", "status_code"],
        )
        self.http_request_duration_seconds = Histogram(
            "http_request_duration_seconds",
            "HTTP request duration in seconds",
            ["service", "route", "method", "status_code"],
            buckets=LATENCY_BUCKETS,
        )
        self.in_flight_requests = Gauge(
            "in_flight_requests",
            "In-flight requests",
            ["service", "route"],
        )
        self.worker_slots_in_use = Gauge(
            "worker_slots_in_use",
            "Worker slots currently in use",
            ["service"],
        )
        self.request_queue_wait_seconds = Histogram(
            "request_queue_wait_seconds",
            "Semaphore queue wait",
            ["service", "route"],
            buckets=LATENCY_BUCKETS,
        )
        self.local_service_time_seconds = Histogram(
            "local_service_time_seconds",
            "Local processing time (no queue, no downstream)",
            ["service", "route"],
            buckets=LATENCY_BUCKETS,
        )
        self.end_to_end_handler_time_seconds = Histogram(
            "end_to_end_handler_time_seconds",
            "End-to-end handler time",
            ["service", "route"],
            buckets=LATENCY_BUCKETS,
        )
        self.worker_busy_seconds_total = Counter(
            "worker_busy_seconds_total",
            "Accumulated worker busy time",
            ["service"],
        )
        self.downstream_calls_total = Counter(
            "downstream_calls_total",
            "Number of downstream calls",
            ["caller", "callee", "status"],
        )
        self.downstream_call_duration_seconds = Histogram(
            "downstream_call_duration_seconds",
            "Duration of downstream calls",
            ["caller", "callee", "status"],
            buckets=LATENCY_BUCKETS,
        )
        self.downstream_errors_total = Counter(
            "downstream_errors_total",
            "Downstream errors",
            ["caller", "callee", "error_type"],
        )
        self.app_errors_total = Counter(
            "app_errors_total",
            "Application-level errors",
            ["service", "route", "error_type"],
        )

        self.process_cpu_percent = Gauge(
            "process_cpu_percent",
            "Process CPU usage percent",
            ["service"],
        )
        self.process_resident_memory_bytes = Gauge(
            "process_resident_memory_bytes",
            "RSS memory in bytes",
            ["service"],
        )
        self.process_virtual_memory_bytes = Gauge(
            "process_virtual_memory_bytes",
            "Virtual memory in bytes",
            ["service"],
        )
        self.process_num_threads = Gauge(
            "process_num_threads",
            "Number of process threads",
            ["service"],
        )
        self.process_open_fds = Gauge(
            "process_open_fds",
            "Number of open file descriptors",
            ["service"],
        )
        self.process_uptime_seconds = Gauge(
            "process_uptime_seconds",
            "Process uptime in seconds",
            ["service"],
        )
