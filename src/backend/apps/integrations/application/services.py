from dataclasses import dataclass
from uuid import UUID

from core.db import BaseAsyncUnitOfWork
from core.errors import ResourceNotFoundError, ValidationFailedError

from apps.integrations.contracts import (
    ExternalLinkCreate,
    ExternalLinkMutationRead,
    ExternalUpdateReceipt,
    IntegrationProviderRead,
    IntegrationProvidersRead,
)
from apps.integrations.domain import (
    ExternalRef,
    IntegrationAdapter,
    IntegrationAdapterRegistry,
    IntegrationEventPublisher,
)
from apps.integrations.infrastructure.repositories import IntegrationRepository
from apps.projects.domain import ProjectGroupType
from apps.tasks.contracts import ExternalLinkRead
from apps.tasks.domain import ExternalLink, ExternalProvider, SyncState


def _external_link_read(link: ExternalLink) -> ExternalLinkRead:
    return ExternalLinkRead(
        id=link.id,
        task_id=link.task_id,
        provider=link.provider,
        external_id=link.external_id,
        external_url=link.external_url,
        last_sync_at=link.last_sync_at,
        sync_state=link.sync_state,
        external_snapshot=dict(link.external_snapshot),
    )


@dataclass(slots=True)
class IntegrationQueryService:
    adapter_registry: IntegrationAdapterRegistry

    async def list_providers(self) -> IntegrationProvidersRead:
        return IntegrationProvidersRead(
            providers=tuple(
                IntegrationProviderRead(provider=provider) for provider in self.adapter_registry.list_providers()
            )
        )


@dataclass(slots=True)
class IntegrationCommandService:
    uow: BaseAsyncUnitOfWork
    repository: IntegrationRepository
    adapter_registry: IntegrationAdapterRegistry
    event_publisher: IntegrationEventPublisher

    async def create_external_link(self, command: ExternalLinkCreate) -> ExternalLinkMutationRead:
        await self._ensure_external_group(task_id=command.task_id, provider=command.provider)
        link = await self.repository.upsert_link(
            task_id=command.task_id,
            ref=ExternalRef(
                provider=command.provider,
                external_id=command.external_id,
                external_url=command.external_url,
                snapshot=command.external_snapshot,
            ),
            sync_state=SyncState.OK,
        )
        await self.uow.commit()
        return ExternalLinkMutationRead(link=_external_link_read(link))

    async def push_task_to_provider(self, task_id: UUID, provider: ExternalProvider) -> ExternalLinkMutationRead:
        task = await self.repository.get_task(task_id)
        await self._ensure_external_group(task_id=task.id, provider=provider)
        adapter = self._adapter_for(provider)
        external_ref = await adapter.create_task(task)
        link = await self.repository.upsert_link(task_id=task.id, ref=external_ref, sync_state=SyncState.OK)
        await self.uow.commit()
        return ExternalLinkMutationRead(link=_external_link_read(link))

    async def update_external_task(self, task_id: UUID, provider: ExternalProvider) -> ExternalLinkMutationRead:
        task = await self.repository.get_task(task_id)
        await self._ensure_external_group(task_id=task.id, provider=provider)
        adapter = self._adapter_for(provider)
        link = await self.repository.get_link_for_task(task_id, provider)
        await adapter.update_task(task, link)
        link = await self.repository.upsert_link(
            task_id=task.id,
            ref=ExternalRef(
                provider=link.provider,
                external_id=link.external_id,
                external_url=link.external_url,
                snapshot=link.external_snapshot,
            ),
            sync_state=SyncState.OK,
        )
        await self.uow.commit()
        return ExternalLinkMutationRead(link=_external_link_read(link))

    async def handle_webhook(self, provider: ExternalProvider, payload: dict[str, object]) -> ExternalUpdateReceipt:
        adapter = self._adapter_for(provider)
        external_task = await adapter.handle_webhook(payload)
        if external_task is None:
            return ExternalUpdateReceipt(provider=provider, external_id=None, task_id=None, accepted=False)

        link = await self.repository.record_external_update(external_task, sync_state=SyncState.OK)
        task_id = link.task_id if link is not None else external_task.task_id
        await self.repository.record_event(
            event_type="external_update_received",
            payload={
                "provider": external_task.provider.value,
                "external_id": external_task.external_id,
                "external_url": external_task.external_url,
                "updated_at": external_task.updated_at.isoformat(),
                "task_id": str(task_id) if task_id is not None else None,
            },
        )
        await self.uow.commit()
        await self.event_publisher.publish_external_update(external_task, task_id=task_id)
        return ExternalUpdateReceipt(
            provider=external_task.provider,
            external_id=external_task.external_id,
            task_id=task_id,
            accepted=True,
        )

    def _adapter_for(self, provider: ExternalProvider) -> IntegrationAdapter:
        adapter = self.adapter_registry.get_adapter(provider)
        if adapter is None:
            raise ResourceNotFoundError(resource="integration adapter", details={"provider": provider.value})
        return adapter

    async def _ensure_external_group(self, *, task_id: UUID, provider: ExternalProvider) -> None:
        policy = await self.repository.get_task_group_policy(task_id)
        if policy is None:
            raise ResourceNotFoundError(resource="task", details={"task_id": str(task_id)})
        if policy.type == ProjectGroupType.LOCAL:
            raise ValidationFailedError(
                details={
                    "task_id": str(task_id),
                    "group_id": str(policy.group_id),
                    "provider": provider.value,
                    "reason": "local_group_does_not_use_external_adapters",
                }
            )
        if policy.provider != provider.value:
            raise ValidationFailedError(
                details={
                    "task_id": str(task_id),
                    "group_id": str(policy.group_id),
                    "provider": provider.value,
                    "group_provider": policy.provider,
                    "reason": "provider_does_not_match_integration_group",
                }
            )
        self._adapter_for(provider)


__all__ = ["IntegrationCommandService", "IntegrationQueryService"]
