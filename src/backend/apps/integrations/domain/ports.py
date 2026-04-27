from collections.abc import Mapping
from datetime import datetime
from typing import Protocol
from uuid import UUID

from apps.integrations.domain.entities import ExternalRef, ExternalTask
from apps.tasks.domain import ExternalLink, ExternalProvider, Task


class IntegrationAdapter(Protocol):
    provider: ExternalProvider

    async def fetch_updates(self, since: datetime) -> list[ExternalTask]:
        """Fetch changed external tasks since the supplied timestamp."""

    async def create_task(self, task: Task) -> ExternalRef:
        """Create a task in the external system and return its stable reference."""

    async def update_task(self, task: Task, link: ExternalLink) -> None:
        """Propagate a local task update to the external system."""

    async def handle_webhook(self, payload: Mapping[str, object]) -> ExternalTask | None:
        """Normalize an inbound provider webhook into an external task update."""


class IntegrationAdapterRegistry(Protocol):
    def list_providers(self) -> tuple[ExternalProvider, ...]:
        """Return providers currently configured in this process."""

    def get_adapter(self, provider: ExternalProvider) -> IntegrationAdapter | None:
        """Return the adapter for the provider, when configured."""


class IntegrationEventPublisher(Protocol):
    async def publish_external_update(self, external_task: ExternalTask, *, task_id: UUID | None) -> None:
        """Publish a normalized external update into the runtime event bus."""


__all__ = ["IntegrationAdapter", "IntegrationAdapterRegistry", "IntegrationEventPublisher"]
