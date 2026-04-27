from typing import Protocol

from apps.tasks.domain.events import TaskEvent


class TaskEventPublisher(Protocol):
    async def publish(self, event: TaskEvent) -> None: ...


class NullTaskEventPublisher:
    async def publish(self, event: TaskEvent) -> None:
        return None


__all__ = ["NullTaskEventPublisher", "TaskEventPublisher"]
