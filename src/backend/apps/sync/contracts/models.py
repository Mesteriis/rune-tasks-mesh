from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from apps.sync.domain import SyncConflictStrategy, SyncMergeAction
from apps.tasks.domain import ExternalProvider, SyncState, TaskStatus


class NormalizedExternalTaskIn(BaseModel):
    provider: ExternalProvider
    external_id: str = Field(min_length=1, max_length=300)
    external_url: str = Field(min_length=1, max_length=1000)
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    status: TaskStatus | None = None
    updated_at: datetime
    snapshot: dict[str, object] = Field(default_factory=dict)
    task_id: UUID | None = None


class SyncRunRequest(BaseModel):
    since: datetime
    strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS


class SyncResultRead(BaseModel):
    provider: ExternalProvider
    external_id: str
    task_id: UUID | None
    action: SyncMergeAction
    sync_state: SyncState
    conflict: bool
    reason: str


class SyncRunRead(BaseModel):
    provider: ExternalProvider
    since: datetime
    strategy: SyncConflictStrategy
    processed: int
    applied: int
    kept_local: int
    conflicts: int
    missing_links: int
    results: tuple[SyncResultRead, ...]


class SyncStatusRead(BaseModel):
    local_groups: int
    external_groups: int
    sync_enabled_groups: int
    external_links: int
    conflicted_links: int


__all__ = [
    "NormalizedExternalTaskIn",
    "SyncResultRead",
    "SyncRunRead",
    "SyncRunRequest",
    "SyncStatusRead",
]
