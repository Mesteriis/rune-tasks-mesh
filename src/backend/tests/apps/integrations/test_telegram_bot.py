from datetime import UTC, datetime
from typing import Any, cast
from uuid import uuid4

from apps.integrations.application import TelegramBotService, TelegramCommandParser, TelegramThreadRef
from apps.integrations.application.telegram import (
    TelegramCreateTaskCommand,
    TelegramListTasksCommand,
    TelegramMoveTaskCommand,
)
from apps.integrations.contracts import TelegramWebhookPayload
from apps.integrations.domain import ExternalRef
from apps.tasks.contracts import TaskCreate, TaskMove, TaskRead
from apps.tasks.domain import ExternalProvider, SyncPolicy, TaskStatus
from tests.helpers import run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeTaskCommands:
    def __init__(self, task: TaskRead) -> None:
        self.task = task
        self.created: list[TaskCreate] = []
        self.moved: list[TaskMove] = []

    async def create_task(self, command: TaskCreate) -> TaskRead:
        self.created.append(command)
        return self.task.model_copy(update={"project_id": command.project_id, "title": command.title})

    async def move_task(self, _task_id: object, command: TaskMove) -> TaskRead:
        self.moved.append(command)
        return self.task.model_copy(
            update={"column_id": command.column_id, "status": command.status or self.task.status}
        )


class _FakeIntegrationRepository:
    def __init__(self) -> None:
        self.links: list[tuple[object, ExternalRef]] = []

    async def upsert_link(self, *, task_id: object, ref: ExternalRef, **_kwargs: object) -> object:
        self.links.append((task_id, ref))
        return object()


class _FakeThreadRepository:
    def __init__(self, tasks: tuple[TaskRead, ...]) -> None:
        self.tasks = tasks
        self.thread_keys: list[str] = []

    async def list_thread_tasks(self, thread_key: str) -> tuple[TaskRead, ...]:
        self.thread_keys.append(thread_key)
        return self.tasks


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


def test_telegram_command_parser_parses_create_list_and_move() -> None:
    project_id = uuid4()
    task_id = uuid4()
    column_id = uuid4()

    create = TelegramCommandParser.parse(f'/task create {project_id} "Trace TeamCity build"')
    listing = TelegramCommandParser.parse("/task list")
    move = TelegramCommandParser.parse(f"/task move {task_id} {column_id} in_progress")

    assert isinstance(create, TelegramCreateTaskCommand)
    assert create.project_id == project_id
    assert create.title == "Trace TeamCity build"
    assert isinstance(listing, TelegramListTasksCommand)
    assert isinstance(move, TelegramMoveTaskCommand)
    assert move.task_id == task_id
    assert move.status == TaskStatus.IN_PROGRESS


def test_telegram_thread_ref_uses_root_when_thread_id_is_absent() -> None:
    assert TelegramThreadRef(chat_id=42, message_thread_id=None).key == "42:root"
    assert TelegramThreadRef(chat_id=42, message_thread_id=7).key == "42:7"


def test_telegram_bot_service_creates_task_and_links_thread() -> None:
    task = _task_read()
    uow = _FakeUow()
    integration_repository = _FakeIntegrationRepository()
    task_commands = _FakeTaskCommands(task)
    service = TelegramBotService(
        uow=cast(Any, uow),
        task_commands=cast(Any, task_commands),
        integration_repository=cast(Any, integration_repository),
        thread_repository=cast(Any, _FakeThreadRepository(())),
    )

    result = run_async(
        service.handle_message(
            TelegramWebhookPayload(
                chat_id=100,
                message_thread_id=5,
                text=f"/task create {task.project_id} Fix flaky sync test",
            )
        )
    )

    assert result.task_id == task.id
    assert task_commands.created[0].title == "Fix flaky sync test"
    assert integration_repository.links[0][1].provider == ExternalProvider.TELEGRAM
    assert integration_repository.links[0][1].external_id == f"100:5:{task.id}"
    assert uow.commit_calls == 1


def test_telegram_bot_service_lists_thread_tasks() -> None:
    task = _task_read()
    thread_repository = _FakeThreadRepository((task,))
    service = TelegramBotService(
        uow=cast(Any, _FakeUow()),
        task_commands=cast(Any, _FakeTaskCommands(task)),
        integration_repository=cast(Any, _FakeIntegrationRepository()),
        thread_repository=cast(Any, thread_repository),
    )

    result = run_async(
        service.handle_message(TelegramWebhookPayload(chat_id=100, message_thread_id=5, text="/task list"))
    )

    assert result.reply == "1 task(s)"
    assert result.tasks == (task,)
    assert thread_repository.thread_keys == ["100:5"]


def test_telegram_bot_service_moves_task() -> None:
    task = _task_read()
    task_commands = _FakeTaskCommands(task)
    target_column_id = uuid4()
    service = TelegramBotService(
        uow=cast(Any, _FakeUow()),
        task_commands=cast(Any, task_commands),
        integration_repository=cast(Any, _FakeIntegrationRepository()),
        thread_repository=cast(Any, _FakeThreadRepository(())),
    )

    result = run_async(
        service.handle_message(
            TelegramWebhookPayload(
                chat_id=100,
                text=f"/task move {task.id} {target_column_id} in_progress",
            )
        )
    )

    assert result.task_id == task.id
    assert task_commands.moved[0].column_id == target_column_id
    assert task_commands.moved[0].status == TaskStatus.IN_PROGRESS
