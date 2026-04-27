from datetime import UTC, datetime
from uuid import UUID, uuid4

from apps.integrations.application import McpTaskToolAdapter
from apps.integrations.contracts import McpToolCall, McpToolName
from apps.sync.contracts import NormalizedExternalTaskIn, SyncResultRead
from apps.sync.domain import SyncConflictStrategy, SyncMergeAction
from apps.tasks.contracts import TaskCreate, TaskMove, TaskRead, TaskUpdate
from apps.tasks.domain import ExternalProvider, SyncPolicy, SyncState, TaskStatus
from tests.helpers import run_async


class _FakeTaskCommands:
    def __init__(self, task: TaskRead) -> None:
        self.task = task
        self.created: list[TaskCreate] = []
        self.updated: list[tuple[UUID, TaskUpdate]] = []
        self.moved: list[tuple[UUID, TaskMove]] = []

    async def create_task(self, command: TaskCreate) -> TaskRead:
        self.created.append(command)
        return self.task.model_copy(update={"title": command.title, "sync_policy": command.sync_policy})

    async def update_task(self, task_id: UUID, command: TaskUpdate) -> TaskRead:
        self.updated.append((task_id, command))
        return self.task.model_copy(update={"title": command.title or self.task.title})

    async def move_task(self, task_id: UUID, command: TaskMove) -> TaskRead:
        self.moved.append((task_id, command))
        return self.task.model_copy(
            update={"column_id": command.column_id, "status": command.status or self.task.status}
        )


class _FakeSyncCommands:
    def __init__(self) -> None:
        self.ingested: list[tuple[NormalizedExternalTaskIn, SyncConflictStrategy]] = []

    async def ingest_external_update(
        self,
        payload: NormalizedExternalTaskIn,
        *,
        strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS,
    ) -> SyncResultRead:
        self.ingested.append((payload, strategy))
        return SyncResultRead(
            provider=payload.provider,
            external_id=payload.external_id,
            task_id=payload.task_id,
            action=SyncMergeAction.APPLY_EXTERNAL,
            sync_state=SyncState.OK,
            conflict=False,
            reason="external_changed_since_last_sync",
        )


def _task_read() -> TaskRead:
    now = datetime.now(UTC)
    return TaskRead(
        id=uuid4(),
        project_id=uuid4(),
        title="Review GitHub sync policy",
        description="",
        status=TaskStatus.TODO,
        column_id=uuid4(),
        created_at=now,
        updated_at=now,
        sync_policy=SyncPolicy.MANUAL,
        entity_version=1,
    )


def test_mcp_task_tool_adapter_lists_expected_tools_with_input_schemas() -> None:
    adapter = McpTaskToolAdapter(task_commands=_FakeTaskCommands(_task_read()), sync_commands=_FakeSyncCommands())

    tools = run_async(adapter.list_tools())

    assert [tool.name for tool in tools.tools] == [
        McpToolName.CREATE_TASK,
        McpToolName.UPDATE_TASK,
        McpToolName.MOVE_TASK,
        McpToolName.SYNC_TASK,
    ]
    assert "properties" in tools.tools[0].input_schema


def test_mcp_task_tool_adapter_calls_create_task() -> None:
    task = _task_read()
    task_commands = _FakeTaskCommands(task)
    adapter = McpTaskToolAdapter(task_commands=task_commands, sync_commands=_FakeSyncCommands())

    result = run_async(
        adapter.call_tool(
            McpToolName.CREATE_TASK,
            McpToolCall(
                arguments={
                    "project_id": str(task.project_id),
                    "title": "Capture release blocker",
                    "sync_policy": "bidirectional",
                }
            ),
        )
    )

    assert result.tool == McpToolName.CREATE_TASK
    assert result.content["title"] == "Capture release blocker"
    assert task_commands.created[0].sync_policy == SyncPolicy.BIDIRECTIONAL


def test_mcp_task_tool_adapter_calls_move_task() -> None:
    task = _task_read()
    task_commands = _FakeTaskCommands(task)
    adapter = McpTaskToolAdapter(task_commands=task_commands, sync_commands=_FakeSyncCommands())
    target_column_id = uuid4()

    result = run_async(
        adapter.call_tool(
            McpToolName.MOVE_TASK,
            McpToolCall(
                arguments={
                    "task_id": str(task.id),
                    "column_id": str(target_column_id),
                    "status": "in_progress",
                }
            ),
        )
    )

    assert result.content["column_id"] == str(target_column_id)
    assert task_commands.moved[0][1].status == TaskStatus.IN_PROGRESS


def test_mcp_task_tool_adapter_calls_sync_task() -> None:
    task = _task_read()
    sync_commands = _FakeSyncCommands()
    adapter = McpTaskToolAdapter(task_commands=_FakeTaskCommands(task), sync_commands=sync_commands)
    updated_at = datetime.now(UTC)

    result = run_async(
        adapter.call_tool(
            McpToolName.SYNC_TASK,
            McpToolCall(
                arguments={
                    "provider": ExternalProvider.GITHUB.value,
                    "external_id": "GH-1",
                    "external_url": "https://github.example/issues/1",
                    "title": "Remote change",
                    "description": "",
                    "status": "in_progress",
                    "updated_at": updated_at.isoformat(),
                    "task_id": str(task.id),
                    "strategy": "external_priority",
                }
            ),
        )
    )

    assert result.tool == McpToolName.SYNC_TASK
    assert result.content["action"] == SyncMergeAction.APPLY_EXTERNAL.value
    assert sync_commands.ingested[0][0].external_id == "GH-1"
    assert sync_commands.ingested[0][1] == SyncConflictStrategy.EXTERNAL_PRIORITY
