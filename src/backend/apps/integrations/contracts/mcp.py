from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field

from apps.sync.domain import SyncConflictStrategy
from apps.tasks.domain import ExternalProvider, SyncPolicy, TaskStatus


class McpToolName(StrEnum):
    CREATE_TASK = "create_task"
    UPDATE_TASK = "update_task"
    MOVE_TASK = "move_task"
    SYNC_TASK = "sync_task"


class McpCreateTaskArgs(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    status: TaskStatus = TaskStatus.TODO
    column_id: UUID | None = None
    sync_policy: SyncPolicy = SyncPolicy.MANUAL


class McpUpdateTaskArgs(BaseModel):
    task_id: UUID
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    status: TaskStatus | None = None
    column_id: UUID | None = None
    sync_policy: SyncPolicy | None = None


class McpMoveTaskArgs(BaseModel):
    task_id: UUID
    column_id: UUID
    status: TaskStatus | None = None


class McpSyncTaskArgs(BaseModel):
    provider: ExternalProvider
    external_id: str = Field(min_length=1, max_length=300)
    external_url: str = Field(min_length=1, max_length=1000)
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    status: TaskStatus | None = None
    updated_at: datetime
    snapshot: dict[str, object] = Field(default_factory=dict)
    task_id: UUID | None = None
    strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS


class McpToolRead(BaseModel):
    name: McpToolName
    description: str
    input_schema: dict[str, object]


class McpToolsRead(BaseModel):
    tools: tuple[McpToolRead, ...]


class McpToolCall(BaseModel):
    arguments: dict[str, object] = Field(default_factory=dict)


class McpToolResult(BaseModel):
    tool: McpToolName
    content: dict[str, object]


__all__ = [
    "McpCreateTaskArgs",
    "McpMoveTaskArgs",
    "McpSyncTaskArgs",
    "McpToolCall",
    "McpToolName",
    "McpToolRead",
    "McpToolResult",
    "McpToolsRead",
    "McpUpdateTaskArgs",
]
