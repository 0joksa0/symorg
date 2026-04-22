from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class ProcessRequest(BaseModel):
    request_size: int = Field(default=1, ge=1)
    work_units: float = Field(default=1.0, ge=0.1)
    jitter: bool = False
    scenario_tag: str | None = None
    experiment_id: str | None = None
    load_profile: str | None = None
    run_id: str | None = None


class ProcessResponse(BaseModel):
    request_id: str
    status: str
    total_duration_ms: float
    gateway_queue_wait_ms: float
    gateway_local_pre_ms: float
    gateway_downstream_ms: float
    gateway_local_post_ms: float
    gateway_local_time_ms: float
    downstream_time_ms: float
    scenario_tag: str
    experiment_id: str
    load_profile: str
    run_id: str
    timestamps: dict[str, str]
    service_a_breakdown: dict[str, Any]


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    timestamp: str
    version: str


class ConfigResponse(BaseModel):
    service_name: str
    version: str
    hostname: str
    python_version: str
    max_concurrency: int
    local_pre_cpu_ms: float
    local_pre_io_ms: float
    local_post_cpu_ms: float
    local_post_io_ms: float
    downstream_timeout_seconds: float


def now_iso() -> str:
    return datetime.now(UTC).isoformat()
