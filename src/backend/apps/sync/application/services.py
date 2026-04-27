from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter
from typing import Protocol
from uuid import UUID

from core.db import BaseAsyncUnitOfWork
from core.errors import ResourceNotFoundError
from core.settings import Settings

from apps.integrations.domain import ExternalTask, IntegrationAdapterRegistry
from apps.sync.contracts import NormalizedExternalTaskIn, SyncResultRead, SyncRunRead, SyncStatusRead
from apps.sync.domain import SyncConflictStrategy, SyncMergeAction, SyncMergePolicy
from apps.sync.infrastructure.repositories import SyncRepository
from apps.tasks.domain import ExternalProvider, SyncState


class SyncEventPublisher(Protocol):
    async def publish_sync_result(self, result: SyncResultRead) -> None:
        """Publish a sync merge result to the realtime bus."""

    async def publish_sync_completed(self, result: SyncRunRead) -> None:
        """Publish a completed provider sync run to the realtime bus."""


@dataclass(slots=True)
class SyncCommandService:
    uow: BaseAsyncUnitOfWork
    repository: SyncRepository
    adapter_registry: IntegrationAdapterRegistry
    event_publisher: SyncEventPublisher
    merge_policy: SyncMergePolicy
    settings: Settings | None = None

    async def ingest_external_update(
        self,
        payload: NormalizedExternalTaskIn,
        *,
        strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS,
    ) -> SyncResultRead:
        result = await self._merge_external_update(_external_task_from_payload(payload), strategy=strategy)
        if result.conflict:
            await self.repository.record_event(event_type="conflict_detected", payload=result.model_dump(mode="json"))
        await self.uow.commit()
        await self.event_publisher.publish_sync_result(result)
        return result

    async def pull_provider_updates(
        self,
        *,
        provider: ExternalProvider,
        since: datetime,
        group_id: UUID | None = None,
        strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS,
    ) -> SyncRunRead:
        adapter = self.adapter_registry.get_adapter(provider)
        if adapter is None:
            raise ResourceNotFoundError(resource="integration adapter", details={"provider": provider.value})

        started_at = datetime.now(UTC)
        started_perf = perf_counter()
        try:
            if (
                self.settings is not None
                and self.settings.system.chaos_mode
                and self.settings.system.chaos_interrupt_sync
            ):
                msg = "chaos interrupt sync"
                raise RuntimeError(msg)
            external_tasks = await adapter.fetch_updates(since)
            results = tuple(
                [
                    await self._merge_external_update(external_task, strategy=strategy)
                    for external_task in external_tasks
                ]
            )
            duration_ms = _duration_ms(started_perf)
            await self.repository.record_sync_run(
                provider=provider,
                group_id=group_id,
                status="completed",
                processed=len(results),
                conflicts=sum(1 for result in results if result.conflict),
                duration_ms=duration_ms,
                started_at=started_at,
                completed_at=datetime.now(UTC),
                error=None,
            )
            run_read = SyncRunRead(
                provider=provider,
                since=since,
                strategy=strategy,
                processed=len(results),
                applied=sum(1 for result in results if result.action == SyncMergeAction.APPLY_EXTERNAL),
                kept_local=sum(1 for result in results if result.action == SyncMergeAction.KEEP_LOCAL),
                conflicts=sum(1 for result in results if result.conflict),
                missing_links=sum(1 for result in results if result.reason == "external_link_not_found"),
                results=results,
            )
            await self.repository.record_event(event_type="sync_completed", payload=run_read.model_dump(mode="json"))
            for conflict in (result for result in results if result.conflict):
                await self.repository.record_event(
                    event_type="conflict_detected",
                    payload=conflict.model_dump(mode="json"),
                )
        except Exception as exc:
            await self.uow.rollback()
            if group_id is not None:
                await self.repository.isolate_group(
                    group_id=group_id,
                    reason=str(exc),
                )
                await self.repository.record_event(
                    event_type="integration_isolated",
                    payload={"group_id": str(group_id), "provider": provider.value, "reason": str(exc)},
                )
            await self.repository.record_sync_run(
                provider=provider,
                group_id=group_id,
                status="failed",
                processed=0,
                conflicts=0,
                duration_ms=_duration_ms(started_perf),
                started_at=started_at,
                completed_at=datetime.now(UTC),
                error=str(exc),
            )
            await self.uow.commit()
            raise

        await self.uow.commit()
        for result in results:
            await self.event_publisher.publish_sync_result(result)
        await self.event_publisher.publish_sync_completed(run_read)

        return run_read

    async def run_group_sync(
        self,
        *,
        group_id: UUID,
        since: datetime,
        strategy: SyncConflictStrategy = SyncConflictStrategy.LAST_WRITE_WINS,
    ) -> tuple[SyncRunRead, ...]:
        policy = await self.repository.get_group_policy(group_id)
        if policy is None:
            raise ResourceNotFoundError(resource="project group", details={"group_id": str(group_id)})
        if not policy.can_sync:
            return ()

        providers = await self.repository.list_group_providers(group_id)
        return tuple(
            [
                await self.pull_provider_updates(provider=provider, since=since, group_id=group_id, strategy=strategy)
                for provider in providers
            ]
        )

    async def read_status(self) -> SyncStatusRead:
        counts = await self.repository.read_status_counts()
        return SyncStatusRead(**counts)

    async def retry_failed_sync(self, *, since: datetime) -> tuple[SyncRunRead, ...]:
        group_ids = await self.repository.list_sync_enabled_group_ids()
        runs: list[SyncRunRead] = []
        for group_id in group_ids:
            runs.extend(await self.run_group_sync(group_id=group_id, since=since))
        return tuple(runs)

    async def _merge_external_update(
        self,
        external_task: ExternalTask,
        *,
        strategy: SyncConflictStrategy,
    ) -> SyncResultRead:
        link = await self.repository.get_link_by_external(external_task.provider, external_task.external_id)
        if link is None:
            return SyncResultRead(
                provider=external_task.provider,
                external_id=external_task.external_id,
                task_id=external_task.task_id,
                action=SyncMergeAction.NOOP,
                sync_state=SyncState.ERROR,
                conflict=False,
                reason="external_link_not_found",
            )

        group_policy = await self.repository.get_task_group_policy(link.task_id)
        if group_policy is None:
            return SyncResultRead(
                provider=external_task.provider,
                external_id=external_task.external_id,
                task_id=link.task_id,
                action=SyncMergeAction.NOOP,
                sync_state=SyncState.ERROR,
                conflict=False,
                reason="local_task_not_found",
            )
        if not group_policy.can_sync:
            return SyncResultRead(
                provider=external_task.provider,
                external_id=external_task.external_id,
                task_id=link.task_id,
                action=SyncMergeAction.NOOP,
                sync_state=SyncState.OK,
                conflict=False,
                reason="local_group_skipped" if group_policy.type.value == "local" else "group_sync_disabled",
            )

        task = await self.repository.get_task_for_link(link)
        if task is None:
            updated_link = await self.repository.update_link_state(
                link=link,
                external_task=external_task,
                sync_state=SyncState.ERROR,
            )
            return SyncResultRead(
                provider=updated_link.provider,
                external_id=updated_link.external_id,
                task_id=updated_link.task_id,
                action=SyncMergeAction.NOOP,
                sync_state=SyncState.ERROR,
                conflict=False,
                reason="local_task_not_found",
            )

        decision = self.merge_policy.decide(
            task=task,
            link=link,
            external_task=external_task,
            strategy=strategy,
        )
        if decision.action == SyncMergeAction.NOOP and decision.reason == "external_not_newer_than_last_sync":
            return SyncResultRead(
                provider=link.provider,
                external_id=link.external_id,
                task_id=link.task_id,
                action=decision.action,
                sync_state=link.sync_state,
                conflict=decision.conflict,
                reason=decision.reason,
            )

        if decision.action == SyncMergeAction.APPLY_EXTERNAL:
            task = await self.repository.apply_external_task(task=task, external_task=external_task)

        updated_link = await self.repository.update_link_state(
            link=link,
            external_task=external_task,
            sync_state=decision.sync_state,
        )
        return SyncResultRead(
            provider=updated_link.provider,
            external_id=updated_link.external_id,
            task_id=task.id,
            action=decision.action,
            sync_state=updated_link.sync_state,
            conflict=decision.conflict,
            reason=decision.reason,
        )


def _external_task_from_payload(payload: NormalizedExternalTaskIn) -> ExternalTask:
    return ExternalTask(
        provider=payload.provider,
        external_id=payload.external_id,
        external_url=payload.external_url,
        title=payload.title,
        description=payload.description,
        status=payload.status,
        updated_at=payload.updated_at,
        snapshot=payload.snapshot,
        task_id=payload.task_id,
    )


def _duration_ms(started_perf: float) -> int:
    return max(0, int((perf_counter() - started_perf) * 1000))


__all__ = ["SyncCommandService", "SyncEventPublisher"]
