from collections.abc import Mapping
from dataclasses import dataclass, field

from apps.integrations.domain import IntegrationAdapter
from apps.integrations.infrastructure.telegram import TelegramIntegrationAdapter
from apps.tasks.domain import ExternalProvider


@dataclass(slots=True)
class InMemoryIntegrationAdapterRegistry:
    adapters: Mapping[ExternalProvider, IntegrationAdapter] = field(default_factory=dict)

    def list_providers(self) -> tuple[ExternalProvider, ...]:
        return tuple(sorted(self.adapters, key=lambda provider: provider.value))

    def get_adapter(self, provider: ExternalProvider) -> IntegrationAdapter | None:
        return self.adapters.get(provider)


default_integration_registry = InMemoryIntegrationAdapterRegistry(
    adapters={ExternalProvider.TELEGRAM: TelegramIntegrationAdapter()}
)


__all__ = ["InMemoryIntegrationAdapterRegistry", "default_integration_registry"]
