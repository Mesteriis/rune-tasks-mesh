from core.events import event_dispatcher


class BackupEventBusPublisher:
    async def publish_backup_completed(self, payload: dict[str, object]) -> None:
        await event_dispatcher.publish("backup_completed", payload)

    async def publish_backup_failed(self, payload: dict[str, object]) -> None:
        await event_dispatcher.publish("backup_failed", payload)


__all__ = ["BackupEventBusPublisher"]
