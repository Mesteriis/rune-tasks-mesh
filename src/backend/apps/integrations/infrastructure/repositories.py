from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from core.db import AsyncRepository, next_entity_version
from core.errors import ResourceNotFoundError
from sqlalchemy import insert, select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backup.infrastructure.tables import system_events_table
from apps.integrations.domain import ExternalRef, ExternalTask
from apps.projects.domain import ProjectGroupType
from apps.projects.infrastructure.tables import project_groups_table, projects_table
from apps.tasks.domain import ExternalLink, ExternalProvider, SyncPolicy, SyncState, Task, TaskStatus
from apps.tasks.infrastructure.tables import external_links_table, tasks_table


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _task_from_row(row: RowMapping) -> Task:
    return Task(
        id=cast(UUID, row["id"]),
        project_id=cast(UUID, row["project_id"]),
        title=cast(str, row["title"]),
        description=cast(str, row["description"]),
        status=TaskStatus(cast(str, row["status"])),
        column_id=cast(UUID, row["column_id"]),
        created_at=cast(datetime, row["created_at"]),
        updated_at=cast(datetime, row["updated_at"]),
        sync_policy=SyncPolicy(cast(str, row["sync_policy"])),
        entity_version=cast(int, row["entity_version"]),
    )


def _external_link_from_row(row: RowMapping) -> ExternalLink:
    return ExternalLink(
        id=cast(UUID, row["id"]),
        task_id=cast(UUID, row["task_id"]),
        provider=ExternalProvider(cast(str, row["provider"])),
        external_id=cast(str, row["external_id"]),
        external_url=cast(str, row["external_url"]),
        last_sync_at=cast(datetime | None, row["last_sync_at"]),
        sync_state=SyncState(cast(str, row["sync_state"])),
        external_snapshot=dict(cast(dict[str, object], row["external_snapshot"])),
    )


class IntegrationRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="IntegrationRepository")

    async def get_task(self, task_id: UUID) -> Task:
        result = await self.session.execute(select(tasks_table).where(tasks_table.c.id == task_id).limit(1))
        row = result.mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError(resource="task", details={"task_id": str(task_id)})
        return _task_from_row(row)

    async def get_task_group_policy(self, task_id: UUID) -> "IntegrationGroupPolicy | None":
        result = await self.session.execute(
            select(
                project_groups_table.c.id.label("group_id"),
                project_groups_table.c.provider,
                project_groups_table.c.group_type,
                project_groups_table.c.sync_enabled,
            )
            .select_from(
                tasks_table.join(projects_table, tasks_table.c.project_id == projects_table.c.id).join(
                    project_groups_table,
                    projects_table.c.group_id == project_groups_table.c.id,
                )
            )
            .where(tasks_table.c.id == task_id)
            .limit(1)
        )
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return IntegrationGroupPolicy(
            group_id=row["group_id"],
            provider=row["provider"],
            type=ProjectGroupType(row["group_type"]),
            sync_enabled=row["sync_enabled"],
        )

    async def get_link_by_external(self, provider: ExternalProvider, external_id: str) -> ExternalLink | None:
        result = await self.session.execute(
            select(external_links_table)
            .where(
                external_links_table.c.provider == provider.value,
                external_links_table.c.external_id == external_id,
            )
            .limit(1)
        )
        row = result.mappings().one_or_none()
        return _external_link_from_row(row) if row is not None else None

    async def get_link_for_task(self, task_id: UUID, provider: ExternalProvider) -> ExternalLink:
        result = await self.session.execute(
            select(external_links_table)
            .where(
                external_links_table.c.task_id == task_id,
                external_links_table.c.provider == provider.value,
            )
            .limit(1)
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError(
                resource="external link",
                details={"task_id": str(task_id), "provider": provider.value},
            )
        return _external_link_from_row(row)

    async def upsert_link(
        self,
        *,
        task_id: UUID,
        ref: ExternalRef,
        sync_state: SyncState = SyncState.OK,
        last_sync_at: datetime | None = None,
    ) -> ExternalLink:
        existing = await self.get_link_by_external(ref.provider, ref.external_id)
        timestamp = last_sync_at or _utcnow()
        entity_version = await next_entity_version(self.session)
        values = {
            "task_id": task_id,
            "provider": ref.provider.value,
            "external_id": ref.external_id,
            "external_url": ref.external_url,
            "last_sync_at": timestamp,
            "sync_state": sync_state.value,
            "external_snapshot": dict(ref.snapshot),
            "entity_version": entity_version,
        }
        columns = (
            external_links_table.c.id,
            external_links_table.c.task_id,
            external_links_table.c.provider,
            external_links_table.c.external_id,
            external_links_table.c.external_url,
            external_links_table.c.last_sync_at,
            external_links_table.c.sync_state,
            external_links_table.c.external_snapshot,
        )
        if existing is None:
            result = await self.session.execute(
                insert(external_links_table).values(id=uuid4(), **values).returning(*columns)
            )
        else:
            result = await self.session.execute(
                update(external_links_table)
                .where(external_links_table.c.id == existing.id)
                .values(**values)
                .returning(*columns)
            )
        return _external_link_from_row(result.mappings().one())

    async def record_external_update(
        self,
        external_task: ExternalTask,
        *,
        sync_state: SyncState = SyncState.OK,
    ) -> ExternalLink | None:
        existing = await self.get_link_by_external(external_task.provider, external_task.external_id)
        if existing is None:
            return None

        result = await self.session.execute(
            update(external_links_table)
            .where(external_links_table.c.id == existing.id)
            .values(
                external_url=external_task.external_url,
                last_sync_at=_utcnow(),
                sync_state=sync_state.value,
                external_snapshot=dict(external_task.snapshot),
                entity_version=await next_entity_version(self.session),
            )
            .returning(
                external_links_table.c.id,
                external_links_table.c.task_id,
                external_links_table.c.provider,
                external_links_table.c.external_id,
                external_links_table.c.external_url,
                external_links_table.c.last_sync_at,
                external_links_table.c.sync_state,
                external_links_table.c.external_snapshot,
            )
        )
        return _external_link_from_row(result.mappings().one())

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        await self.session.execute(
            insert(system_events_table).values(
                id=uuid4(),
                event_type=event_type,
                payload=payload,
                occurred_at=_utcnow(),
                entity_version=await next_entity_version(self.session),
            )
        )


@dataclass(slots=True, frozen=True)
class IntegrationGroupPolicy:
    group_id: UUID
    provider: str | None
    type: ProjectGroupType
    sync_enabled: bool


__all__ = ["IntegrationGroupPolicy", "IntegrationRepository"]
