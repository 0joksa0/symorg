from __future__ import annotations

from pydantic import BaseModel, Field


class WorkRequest(BaseModel):
    request_size: int = Field(default=1, ge=1)
    work_units: float = Field(default=1.0, ge=0.1)
    jitter: bool = False
    scenario_tag: str | None = None
    experiment_id: str | None = None
    load_profile: str | None = None
    run_id: str | None = None


class WorkResponse(BaseModel):
    request_id: str
    service_b_queue_wait_ms: float
    service_b_service_ms: float
    service_b_total_ms: float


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
    service_b_cpu_ms: float
    service_b_io_ms: float
