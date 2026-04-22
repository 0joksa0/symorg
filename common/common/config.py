"""Service settings."""

from __future__ import annotations

import os
import platform
from dataclasses import asdict, dataclass

from .utils import get_hostname


@dataclass(slots=True)
class CommonSettings:
    service_name: str
    version: str
    max_concurrency: int
    local_pre_cpu_ms: float
    local_pre_io_ms: float
    local_post_cpu_ms: float
    local_post_io_ms: float
    resource_sample_interval_seconds: float
    app_port: int

    def to_debug_dict(self) -> dict[str, str | int | float]:
        data = asdict(self)
        data["hostname"] = get_hostname()
        data["python_version"] = platform.python_version()
        return data


@dataclass(slots=True)
class GatewaySettings(CommonSettings):
    service_a_url: str
    downstream_timeout_seconds: float
    trace_export_enabled: bool
    traces_root: str


@dataclass(slots=True)
class ServiceASettings(CommonSettings):
    service_b_url: str
    downstream_timeout_seconds: float


@dataclass(slots=True)
class ServiceBSettings(CommonSettings):
    service_b_cpu_ms: float
    service_b_io_ms: float


def _env_float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _env_str(name: str, default: str) -> str:
    return os.getenv(name, default)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def load_gateway_settings() -> GatewaySettings:
    return GatewaySettings(
        service_name="gateway",
        version=_env_str("APP_VERSION", "0.1.0"),
        max_concurrency=_env_int("MAX_CONCURRENCY_GATEWAY", 32),
        local_pre_cpu_ms=_env_float("LOCAL_PRE_CPU_MS", 2.0),
        local_pre_io_ms=_env_float("LOCAL_PRE_IO_MS", 1.0),
        local_post_cpu_ms=_env_float("LOCAL_POST_CPU_MS", 1.0),
        local_post_io_ms=_env_float("LOCAL_POST_IO_MS", 1.0),
        resource_sample_interval_seconds=_env_float("RESOURCE_SAMPLE_INTERVAL_SECONDS", 1.0),
        app_port=_env_int("APP_PORT", 8000),
        service_a_url=_env_str("SERVICE_A_URL", "http://service_a:8001"),
        downstream_timeout_seconds=_env_float("DOWNSTREAM_TIMEOUT_SECONDS", 3.0),
        trace_export_enabled=_env_bool("TRACE_EXPORT_ENABLED", True),
        traces_root=_env_str("TRACES_ROOT", "/results/traces"),
    )


def load_service_a_settings() -> ServiceASettings:
    return ServiceASettings(
        service_name="service_a",
        version=_env_str("APP_VERSION", "0.1.0"),
        max_concurrency=_env_int("MAX_CONCURRENCY_A", 32),
        local_pre_cpu_ms=_env_float("LOCAL_PRE_CPU_MS", 2.0),
        local_pre_io_ms=_env_float("LOCAL_PRE_IO_MS", 1.0),
        local_post_cpu_ms=_env_float("LOCAL_POST_CPU_MS", 1.0),
        local_post_io_ms=_env_float("LOCAL_POST_IO_MS", 1.0),
        resource_sample_interval_seconds=_env_float("RESOURCE_SAMPLE_INTERVAL_SECONDS", 1.0),
        app_port=_env_int("APP_PORT", 8001),
        service_b_url=_env_str("SERVICE_B_URL", "http://service_b:8002"),
        downstream_timeout_seconds=_env_float("DOWNSTREAM_TIMEOUT_SECONDS", 3.0),
    )


def load_service_b_settings() -> ServiceBSettings:
    return ServiceBSettings(
        service_name="service_b",
        version=_env_str("APP_VERSION", "0.1.0"),
        max_concurrency=_env_int("MAX_CONCURRENCY_B", 32),
        local_pre_cpu_ms=0.0,
        local_pre_io_ms=0.0,
        local_post_cpu_ms=0.0,
        local_post_io_ms=0.0,
        resource_sample_interval_seconds=_env_float("RESOURCE_SAMPLE_INTERVAL_SECONDS", 1.0),
        app_port=_env_int("APP_PORT", 8002),
        service_b_cpu_ms=_env_float("SERVICE_B_CPU_MS", 4.0),
        service_b_io_ms=_env_float("SERVICE_B_IO_MS", 2.0),
    )
