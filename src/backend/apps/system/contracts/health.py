from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class LivenessProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    service: str


class DependencyProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: Literal["ok", "error"]
    detail: str | None = None


class ReadinessProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "error"]
    service: str
    checks: tuple[DependencyProbe, ...]


SystemComponentStatus = Literal["ok", "degraded", "failed"]
SystemMode = Literal["normal", "degraded", "recovery", "restore"]
DriftStatus = Literal["ok", "drift_detected", "unknown"]


class SystemStatusRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    last_backup_at: datetime | None
    last_sync_at: datetime | None
    last_successful_backup_at: datetime | None
    last_failed_backup_at: datetime | None
    failed_jobs_count: int
    queue_depth_sync: int
    queue_depth_backup: int
    state_hash: str | None
    last_invariant_check_at: datetime | None
    drift_status: DriftStatus
    queue_health: SystemComponentStatus
    system_mode: SystemMode


class SystemHealthRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "error"]
    service: str
    checks: tuple[DependencyProbe, ...]
    backup: SystemComponentStatus
    sync: SystemComponentStatus
    adapters: dict[str, SystemComponentStatus]


class SystemMetricsRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sync_duration: int | None
    backup_duration: int | None
    tasks_count: int
    events_count: int


class DeadLetterJobRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    queue_name: str
    job_type: str
    attempts: int
    max_attempts: int
    last_error: str | None
    payload: dict[str, object]
    updated_at: datetime


class DeadLetterJobsRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jobs: tuple[DeadLetterJobRead, ...]


__all__ = [
    "DeadLetterJobRead",
    "DeadLetterJobsRead",
    "DependencyProbe",
    "DriftStatus",
    "LivenessProbe",
    "ReadinessProbe",
    "SystemComponentStatus",
    "SystemHealthRead",
    "SystemMetricsRead",
    "SystemMode",
    "SystemStatusRead",
]
