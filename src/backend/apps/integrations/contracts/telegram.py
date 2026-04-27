from uuid import UUID

from pydantic import BaseModel, Field

from apps.tasks.contracts import TaskRead


class TelegramWebhookPayload(BaseModel):
    chat_id: int
    text: str = Field(min_length=1)
    message_thread_id: int | None = None


class TelegramCommandResult(BaseModel):
    reply: str
    task_id: UUID | None = None
    tasks: tuple[TaskRead, ...] = ()


__all__ = ["TelegramCommandResult", "TelegramWebhookPayload"]

