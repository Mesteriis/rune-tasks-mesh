from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from apps.tasks.domain import ExternalProvider, SyncPolicy, SyncState, TaskStatus


class TaskColumnCreate(BaseModel):
    project_id: UUID
    name: str = Field(min_length=1, max_length=120)
    order: int = Field(ge=0)


class TaskCreate(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    status: TaskStatus = TaskStatus.TODO
    column_id: UUID | None = None
    sync_policy: SyncPolicy = SyncPolicy.MANUAL


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    status: TaskStatus | None = None
    column_id: UUID | None = None
    sync_policy: SyncPolicy | None = None


class TaskMove(BaseModel):
    column_id: UUID
    status: TaskStatus | None = None


class ExternalLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    provider: ExternalProvider
    external_id: str
    external_url: str
    last_sync_at: datetime | None
    sync_state: SyncState
    external_snapshot: dict[str, object]


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    description: str
    status: TaskStatus
    column_id: UUID
    created_at: datetime
    updated_at: datetime
    sync_policy: SyncPolicy
    entity_version: int
    external_links: tuple[ExternalLinkRead, ...] = ()


class TaskColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    order: int


class TaskColumnsRead(BaseModel):
    columns: tuple[TaskColumnRead, ...]


class KanbanColumnRead(TaskColumnRead):
    tasks: tuple[TaskRead, ...] = ()


class KanbanBoardRead(BaseModel):
    project_id: UUID
    project_name: str
    columns: tuple[KanbanColumnRead, ...]


class TasksRead(BaseModel):
    tasks: tuple[TaskRead, ...]


__all__ = [
    "ExternalLinkRead",
    "KanbanBoardRead",
    "KanbanColumnRead",
    "TaskColumnCreate",
    "TaskColumnRead",
    "TaskColumnsRead",
    "TaskCreate",
    "TaskMove",
    "TaskRead",
    "TaskUpdate",
    "TasksRead",
]
