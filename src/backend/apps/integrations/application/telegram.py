import shlex
from dataclasses import dataclass
from uuid import UUID

from core.db import BaseAsyncUnitOfWork

from apps.integrations.contracts import TelegramCommandResult, TelegramWebhookPayload
from apps.integrations.domain import ExternalRef
from apps.integrations.infrastructure.repositories import IntegrationRepository
from apps.integrations.infrastructure.telegram_repositories import TelegramThreadRepository
from apps.tasks.application import TaskCommandService
from apps.tasks.contracts import TaskCreate, TaskMove
from apps.tasks.domain import ExternalProvider, TaskStatus


@dataclass(slots=True, frozen=True)
class TelegramThreadRef:
    chat_id: int
    message_thread_id: int | None

    @property
    def key(self) -> str:
        return f"{self.chat_id}:{self.message_thread_id if self.message_thread_id is not None else 'root'}"


@dataclass(slots=True, frozen=True)
class TelegramCreateTaskCommand:
    project_id: UUID
    title: str


@dataclass(slots=True, frozen=True)
class TelegramListTasksCommand:
    pass


@dataclass(slots=True, frozen=True)
class TelegramMoveTaskCommand:
    task_id: UUID
    column_id: UUID
    status: TaskStatus | None


TelegramCommand = TelegramCreateTaskCommand | TelegramListTasksCommand | TelegramMoveTaskCommand


class TelegramCommandParser:
    @staticmethod
    def parse(text: str) -> TelegramCommand | None:
        parts = shlex.split(text)
        if len(parts) < 2 or parts[0].split("@", 1)[0] != "/task":
            return None

        command = parts[1].lower()
        try:
            if command == "create" and len(parts) >= 4:
                return TelegramCreateTaskCommand(project_id=UUID(parts[2]), title=" ".join(parts[3:]))

            if command == "list" and len(parts) == 2:
                return TelegramListTasksCommand()

            if command == "move" and len(parts) in {4, 5}:
                return TelegramMoveTaskCommand(
                    task_id=UUID(parts[2]),
                    column_id=UUID(parts[3]),
                    status=TaskStatus(parts[4]) if len(parts) == 5 else None,
                )
        except ValueError:
            return None

        return None


@dataclass(slots=True)
class TelegramBotService:
    uow: BaseAsyncUnitOfWork
    task_commands: TaskCommandService
    integration_repository: IntegrationRepository
    thread_repository: TelegramThreadRepository

    async def handle_message(self, payload: TelegramWebhookPayload) -> TelegramCommandResult:
        thread = TelegramThreadRef(chat_id=payload.chat_id, message_thread_id=payload.message_thread_id)
        command = TelegramCommandParser.parse(payload.text)
        if command is None:
            return TelegramCommandResult(reply=_usage())

        if isinstance(command, TelegramCreateTaskCommand):
            task = await self.task_commands.create_task(
                TaskCreate(project_id=command.project_id, title=command.title)
            )
            await self.integration_repository.upsert_link(
                task_id=task.id,
                ref=ExternalRef(
                    provider=ExternalProvider.TELEGRAM,
                    external_id=f"{thread.key}:{task.id}",
                    external_url=f"telegram://{thread.key}/{task.id}",
                    snapshot={
                        "thread_key": thread.key,
                        "chat_id": payload.chat_id,
                        "message_thread_id": payload.message_thread_id,
                    },
                ),
            )
            await self.uow.commit()
            return TelegramCommandResult(reply=f"Created task {task.id}", task_id=task.id, tasks=(task,))

        if isinstance(command, TelegramListTasksCommand):
            tasks = await self.thread_repository.list_thread_tasks(thread.key)
            return TelegramCommandResult(reply=f"{len(tasks)} task(s)", tasks=tasks)

        task = await self.task_commands.move_task(
            command.task_id,
            TaskMove(column_id=command.column_id, status=command.status),
        )
        return TelegramCommandResult(reply=f"Moved task {task.id}", task_id=task.id, tasks=(task,))


def _usage() -> str:
    return "Use /task create <project_id> <title>, /task list, or /task move <task_id> <column_id> [status]."


__all__ = [
    "TelegramBotService",
    "TelegramCommandParser",
    "TelegramCreateTaskCommand",
    "TelegramListTasksCommand",
    "TelegramMoveTaskCommand",
    "TelegramThreadRef",
]
