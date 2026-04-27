from core.events import event_dispatcher

from apps.sync.contracts import SyncResultRead, SyncRunRead


class SyncEventBusPublisher:
    async def publish_sync_result(self, result: SyncResultRead) -> None:
        await event_dispatcher.publish(
            "sync_update_applied" if not result.conflict else "conflict_detected",
            result.model_dump(mode="json"),
        )

    async def publish_sync_completed(self, result: SyncRunRead) -> None:
        await event_dispatcher.publish("sync_completed", result.model_dump(mode="json"))


__all__ = ["SyncEventBusPublisher"]
