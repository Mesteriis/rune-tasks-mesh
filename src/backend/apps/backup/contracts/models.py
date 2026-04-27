from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from apps.backup.domain import BackupRunStatus


class BackupRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: BackupRunStatus
    content_hash: str
    backup_path: str
    committed: bool
    commit_sha: str | None
    snapshot_id: UUID | None
    snapshot_created_at: datetime | None
    snapshot_version: int | None
    state_hash: str | None
    duration_ms: int | None
    started_at: datetime
    completed_at: datetime | None
    error: str | None


class BackupStatusRead(BaseModel):
    last_run: BackupRunRead | None
    status: BackupRunStatus | None
    last_backup_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None


class BackupJobEnqueueRead(BaseModel):
    enqueued: bool
    queue: str
    job: str
    job_id: UUID


class RestoreResultRead(BaseModel):
    snapshot_id: UUID
    snapshot_version: int
    restored_groups: int
    restored_projects: int
    restored_columns: int
    restored_tasks: int
    restored_relations: int
    restored_events: int


class ReplayTaskRead(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: str
    status: str
    column_id: UUID
    sync_policy: str
    entity_version: int


class ReplayResultRead(BaseModel):
    applied_events: int
    skipped_events: int
    tasks_count: int
    state_hash: str
    tasks: tuple[ReplayTaskRead, ...]


__all__ = [
    "BackupJobEnqueueRead",
    "BackupRunRead",
    "BackupStatusRead",
    "ReplayResultRead",
    "ReplayTaskRead",
    "RestoreResultRead",
]
