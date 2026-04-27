from core.events import event_dispatcher

from apps.sync.contracts import SyncResultRead


class SyncEventBusPublisher:
    async def publish_sync_result(self, result: SyncResultRead) -> None:
        await event_dispatcher.publish(
            "sync_update_applied" if not result.conflict else "sync_conflict",
            result.model_dump(mode="json"),
        )


__all__ = ["SyncEventBusPublisher"]

