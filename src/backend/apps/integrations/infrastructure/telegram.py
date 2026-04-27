from collections.abc import Mapping
from datetime import datetime

from apps.integrations.domain import ExternalRef, ExternalTask
from apps.tasks.domain import ExternalLink, ExternalProvider, Task


class TelegramIntegrationAdapter:
    provider = ExternalProvider.TELEGRAM

    async def fetch_updates(self, _since: datetime) -> list[ExternalTask]:
        return []

    async def create_task(self, task: Task) -> ExternalRef:
        return ExternalRef(
            provider=self.provider,
            external_id=f"telegram-task:{task.id}",
            external_url=f"telegram://task/{task.id}",
            snapshot={"task_id": str(task.id), "title": task.title},
        )

    async def update_task(self, _task: Task, _link: ExternalLink) -> None:
        return None

    async def handle_webhook(self, _payload: Mapping[str, object]) -> ExternalTask | None:
        return None


__all__ = ["TelegramIntegrationAdapter"]

