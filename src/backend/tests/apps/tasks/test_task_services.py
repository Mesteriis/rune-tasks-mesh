from datetime import UTC, datetime
from typing import Any, cast
from uuid import uuid4

from apps.tasks.application.services import TaskCommandService
from apps.tasks.contracts import TaskColumnCreate, TaskCreate, TaskMove, TaskUpdate
from apps.tasks.domain import SyncPolicy, Task, TaskColumn, TaskEvent, TaskStatus
from tests.helpers import build_settings, run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeTaskRepository:
    def __init__(self, task: Task, column: TaskColumn) -> None:
        self.task = task
        self.column = column
        self.events: list[dict[str, object]] = []

    async def create_column(self, command: TaskColumnCreate) -> TaskColumn:
        return TaskColumn(id=self.column.id, project_id=command.project_id, name=command.name, order=command.order)

    async def create_task(self, command: TaskCreate) -> Task:
        return Task(
            id=self.task.id,
            project_id=command.project_id,
            title=command.title,
            description=command.description,
            status=command.status,
            column_id=self.task.column_id,
            created_at=self.task.created_at,
            updated_at=self.task.updated_at,
            sync_policy=command.sync_policy,
            entity_version=self.task.entity_version,
        )

    async def update_task(self, _task_id: object, command: TaskUpdate) -> Task:
        return Task(
            id=self.task.id,
            project_id=self.task.project_id,
            title=command.title or self.task.title,
            description=command.description or self.task.description,
            status=command.status or self.task.status,
            column_id=command.column_id or self.task.column_id,
            created_at=self.task.created_at,
            updated_at=datetime.now(UTC),
            sync_policy=command.sync_policy or self.task.sync_policy,
            entity_version=self.task.entity_version + 1,
        )

    async def move_task(self, _task_id: object, command: TaskMove) -> Task:
        return Task(
            id=self.task.id,
            project_id=self.task.project_id,
            title=self.task.title,
            description=self.task.description,
            status=command.status or self.task.status,
            column_id=command.column_id,
            created_at=self.task.created_at,
            updated_at=datetime.now(UTC),
            sync_policy=self.task.sync_policy,
            entity_version=self.task.entity_version + 1,
        )

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        self.events.append({"event_type": event_type, "payload": payload})


class _CapturePublisher:
    def __init__(self) -> None:
        self.events: list[TaskEvent] = []

    async def publish(self, event: TaskEvent) -> None:
        self.events.append(event)


def _task_fixture() -> Task:
    now = datetime.now(UTC)
    return Task(
        id=uuid4(),
        project_id=uuid4(),
        title="Trace failing TeamCity build",
        description="",
        status=TaskStatus.TODO,
        column_id=uuid4(),
        created_at=now,
        updated_at=now,
        sync_policy=SyncPolicy.MANUAL,
        entity_version=1,
    )


def test_task_command_service_creates_task_and_publishes_event_after_commit() -> None:
    task = _task_fixture()
    uow = _FakeUow()
    publisher = _CapturePublisher()
    service = TaskCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, _FakeTaskRepository(task, TaskColumn(uuid4(), task.project_id, "Todo", 0))),
        event_publisher=publisher,
    )

    created = run_async(
        service.create_task(
            TaskCreate(
                project_id=task.project_id,
                title=task.title,
                description="",
                column_id=task.column_id,
            )
        )
    )

    assert created.id == task.id
    assert created.sync_policy == SyncPolicy.MANUAL
    assert uow.commit_calls == 1
    assert [event.name for event in publisher.events] == ["task_created"]
    assert publisher.events[0].payload["entity_version"] == 1


def test_task_command_service_moves_task_and_emits_task_moved() -> None:
    task = _task_fixture()
    target_column_id = uuid4()
    uow = _FakeUow()
    publisher = _CapturePublisher()
    service = TaskCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, _FakeTaskRepository(task, TaskColumn(uuid4(), task.project_id, "Todo", 0))),
        event_publisher=publisher,
    )

    moved = run_async(service.move_task(task.id, TaskMove(column_id=target_column_id, status=TaskStatus.IN_PROGRESS)))

    assert moved.column_id == target_column_id
    assert moved.status == TaskStatus.IN_PROGRESS
    assert uow.commit_calls == 1
    assert publisher.events[0].name == "task_moved"
    assert publisher.events[0].payload["column_id"] == str(target_column_id)
    assert publisher.events[0].payload["status"] == "in_progress"
    assert publisher.events[0].payload["entity_version"] == 2


def test_task_command_service_chaos_drop_events_records_explicit_drop_marker() -> None:
    task = _task_fixture()
    repository = _FakeTaskRepository(task, TaskColumn(uuid4(), task.project_id, "Todo", 0))
    service = TaskCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        event_publisher=_CapturePublisher(),
        settings=build_settings(system={"chaos_mode": True, "chaos_drop_events": True}),
    )

    run_async(
        service.create_task(
            TaskCreate(
                project_id=task.project_id,
                title=task.title,
                description="",
                column_id=task.column_id,
            )
        )
    )

    assert repository.events == [
        {
            "event_type": "chaos_event_dropped",
            "payload": {
                "dropped_event_type": "task_created",
                "task_id": str(task.id),
                "entity_version": 1,
            },
        }
    ]
