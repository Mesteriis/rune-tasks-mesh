from typing import Protocol, cast
from uuid import UUID

from pydantic import BaseModel

from apps.integrations.contracts import (
    McpCreateTaskArgs,
    McpMoveTaskArgs,
    McpSyncTaskArgs,
    McpToolCall,
    McpToolName,
    McpToolRead,
    McpToolResult,
    McpToolsRead,
    McpUpdateTaskArgs,
)
from apps.sync.contracts import NormalizedExternalTaskIn, SyncResultRead
from apps.sync.domain import SyncConflictStrategy
from apps.tasks.contracts import TaskCreate, TaskMove, TaskRead, TaskUpdate


class McpTaskCommandPort(Protocol):
    async def create_task(self, command: TaskCreate) -> TaskRead:
        """Create a local task."""

    async def update_task(self, task_id: UUID, command: TaskUpdate) -> TaskRead:
        """Update a local task."""

    async def move_task(self, task_id: UUID, command: TaskMove) -> TaskRead:
        """Move a local task across columns."""


class McpSyncCommandPort(Protocol):
    async def ingest_external_update(
        self,
        payload: NormalizedExternalTaskIn,
        *,
        strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS,
    ) -> SyncResultRead:
        """Apply a normalized external update through sync merge policy."""


class McpTaskToolAdapter:
    def __init__(self, *, task_commands: McpTaskCommandPort, sync_commands: McpSyncCommandPort) -> None:
        self._task_commands = task_commands
        self._sync_commands = sync_commands

    async def list_tools(self) -> McpToolsRead:
        return McpToolsRead(
            tools=(
                _tool(McpToolName.CREATE_TASK, "Create a local task.", McpCreateTaskArgs),
                _tool(McpToolName.UPDATE_TASK, "Update a local task.", McpUpdateTaskArgs),
                _tool(McpToolName.MOVE_TASK, "Move a local task to another kanban column.", McpMoveTaskArgs),
                _tool(McpToolName.SYNC_TASK, "Apply a normalized external task update.", McpSyncTaskArgs),
            )
        )

    async def call_tool(self, tool_name: McpToolName, call: McpToolCall) -> McpToolResult:
        if tool_name == McpToolName.CREATE_TASK:
            create_args = McpCreateTaskArgs.model_validate(call.arguments)
            task = await self._task_commands.create_task(
                TaskCreate(
                    project_id=create_args.project_id,
                    title=create_args.title,
                    description=create_args.description,
                    status=create_args.status,
                    column_id=create_args.column_id,
                    sync_policy=create_args.sync_policy,
                )
            )
            return _result(tool_name, task.model_dump(mode="json"))

        if tool_name == McpToolName.UPDATE_TASK:
            update_args = McpUpdateTaskArgs.model_validate(call.arguments)
            task = await self._task_commands.update_task(
                update_args.task_id,
                TaskUpdate(
                    title=update_args.title,
                    description=update_args.description,
                    status=update_args.status,
                    column_id=update_args.column_id,
                    sync_policy=update_args.sync_policy,
                ),
            )
            return _result(tool_name, task.model_dump(mode="json"))

        if tool_name == McpToolName.MOVE_TASK:
            move_args = McpMoveTaskArgs.model_validate(call.arguments)
            task = await self._task_commands.move_task(
                move_args.task_id,
                TaskMove(column_id=move_args.column_id, status=move_args.status),
            )
            return _result(tool_name, task.model_dump(mode="json"))

        sync_args = McpSyncTaskArgs.model_validate(call.arguments)
        sync_result = await self._sync_commands.ingest_external_update(
            NormalizedExternalTaskIn(
                provider=sync_args.provider,
                external_id=sync_args.external_id,
                external_url=sync_args.external_url,
                title=sync_args.title,
                description=sync_args.description,
                status=sync_args.status,
                updated_at=sync_args.updated_at,
                snapshot=sync_args.snapshot,
                task_id=sync_args.task_id,
            ),
            strategy=sync_args.strategy,
        )
        return _result(tool_name, sync_result.model_dump(mode="json"))


def _tool(name: McpToolName, description: str, model: type[BaseModel]) -> McpToolRead:
    schema = cast(dict[str, object], model.model_json_schema())
    return McpToolRead(name=name, description=description, input_schema=schema)


def _result(tool_name: McpToolName, content: dict[str, object]) -> McpToolResult:
    return McpToolResult(tool=tool_name, content=content)


__all__ = ["McpSyncCommandPort", "McpTaskCommandPort", "McpTaskToolAdapter"]
