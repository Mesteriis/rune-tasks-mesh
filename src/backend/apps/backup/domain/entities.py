from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class BackupRunStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    RUNNING = "running"


@dataclass(slots=True, frozen=True)
class BackupRun:
    id: UUID
    status: BackupRunStatus
    content_hash: str
    backup_path: str
    committed: bool
    commit_sha: str | None
    started_at: datetime
    completed_at: datetime | None
    error: str | None


@dataclass(slots=True, frozen=True)
class SystemEvent:
    id: UUID
    event_type: str
    payload: dict[str, object]
    occurred_at: datetime


__all__ = ["BackupRun", "BackupRunStatus", "SystemEvent"]
