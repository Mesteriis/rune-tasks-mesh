from core.events import event_dispatcher

from apps.tasks.domain import TaskEvent, TaskEventPublisher


class TaskEventBusPublisher(TaskEventPublisher):
    async def publish(self, event: TaskEvent) -> None:
        await event_dispatcher.publish(
            event.name,
            {
                "task_id": str(event.task_id),
                "project_id": str(event.project_id),
                "occurred_at": event.occurred_at.isoformat(),
                **event.payload,
            },
        )


__all__ = ["TaskEventBusPublisher"]
