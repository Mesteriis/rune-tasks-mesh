from uuid import UUID

from core.events import event_dispatcher

from apps.integrations.domain import ExternalTask


class IntegrationEventBusPublisher:
    async def publish_external_update(self, external_task: ExternalTask, *, task_id: UUID | None) -> None:
        await event_dispatcher.publish(
            "external_update_received",
            {
                "provider": external_task.provider.value,
                "external_id": external_task.external_id,
                "external_url": external_task.external_url,
                "updated_at": external_task.updated_at.isoformat(),
                "task_id": str(task_id) if task_id is not None else None,
            },
        )


__all__ = ["IntegrationEventBusPublisher"]

