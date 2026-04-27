from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from core.db import AsyncRepository, next_entity_version
from core.errors import ValidationFailedError
from sqlalchemy import func, insert, select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backup.infrastructure.tables import system_events_table
from apps.integrations.domain import ExternalTask
from apps.projects.domain import ProjectGroupType
from apps.projects.infrastructure.tables import project_groups_table, projects_table
from apps.sync.infrastructure.tables import sync_runs_table
from apps.tasks.domain import ExternalLink, ExternalProvider, SyncPolicy, SyncState, Task, TaskStatus
from apps.tasks.infrastructure.tables import external_links_table, tasks_table


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _task_from_row(row: RowMapping) -> Task:
    return Task(
        id=row["id"],
        project_id=row["project_id"],
        title=row["title"],
        description=row["description"],
        status=TaskStatus(row["status"]),
        column_id=row["column_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        sync_policy=SyncPolicy(row["sync_policy"]),
        entity_version=row["entity_version"],
    )


def _external_link_from_row(row: RowMapping) -> ExternalLink:
    return ExternalLink(
        id=row["id"],
        task_id=row["task_id"],
        provider=ExternalProvider(row["provider"]),
        external_id=row["external_id"],
        external_url=row["external_url"],
        last_sync_at=row["last_sync_at"],
        sync_state=SyncState(row["sync_state"]),
        external_snapshot=dict(cast(dict[str, object], row["external_snapshot"])),
    )


class SyncRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="SyncRepository")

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

    async def get_task_for_link(self, link: ExternalLink) -> Task | None:
        result = await self.session.execute(select(tasks_table).where(tasks_table.c.id == link.task_id).limit(1))
        row = result.mappings().one_or_none()
        return _task_from_row(row) if row is not None else None

    async def get_task_group_policy(self, task_id: UUID) -> "SyncGroupPolicy | None":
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
        return SyncGroupPolicy(
            group_id=row["group_id"],
            provider=row["provider"],
            type=ProjectGroupType(row["group_type"]),
            sync_enabled=row["sync_enabled"],
        )

    async def get_group_policy(self, group_id: UUID) -> "SyncGroupPolicy | None":
        result = await self.session.execute(
            select(
                project_groups_table.c.id,
                project_groups_table.c.provider,
                project_groups_table.c.group_type,
                project_groups_table.c.sync_enabled,
            )
            .where(project_groups_table.c.id == group_id)
            .limit(1)
        )
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return SyncGroupPolicy(
            group_id=row["id"],
            provider=row["provider"],
            type=ProjectGroupType(row["group_type"]),
            sync_enabled=row["sync_enabled"],
        )

    async def list_group_providers(self, group_id: UUID) -> tuple[ExternalProvider, ...]:
        result = await self.session.execute(
            select(project_groups_table.c.provider)
            .where(
                project_groups_table.c.id == group_id,
                project_groups_table.c.group_type == ProjectGroupType.EXTERNAL.value,
                project_groups_table.c.sync_enabled.is_(True),
            )
            .limit(1)
        )
        provider = result.scalar_one_or_none()
        return (ExternalProvider(provider),) if provider is not None else ()

    async def list_sync_enabled_group_ids(self) -> tuple[UUID, ...]:
        result = await self.session.execute(
            select(project_groups_table.c.id)
            .where(
                project_groups_table.c.group_type == ProjectGroupType.EXTERNAL.value,
                project_groups_table.c.sync_enabled.is_(True),
            )
            .order_by(project_groups_table.c.name)
        )
        return tuple(row[0] for row in result.all())

    async def read_status_counts(self) -> dict[str, int]:
        local_groups = await self.session.scalar(
            select(func.count()).select_from(project_groups_table).where(project_groups_table.c.group_type == "local")
        )
        external_groups = await self.session.scalar(
            select(func.count())
            .select_from(project_groups_table)
            .where(project_groups_table.c.group_type == "external")
        )
        sync_enabled_groups = await self.session.scalar(
            select(func.count()).select_from(project_groups_table).where(project_groups_table.c.sync_enabled.is_(True))
        )
        external_links = await self.session.scalar(select(func.count()).select_from(external_links_table))
        conflicted_links = await self.session.scalar(
            select(func.count())
            .select_from(external_links_table)
            .where(external_links_table.c.sync_state == "conflict")
        )
        return {
            "local_groups": local_groups or 0,
            "external_groups": external_groups or 0,
            "sync_enabled_groups": sync_enabled_groups or 0,
            "external_links": external_links or 0,
            "conflicted_links": conflicted_links or 0,
        }

    async def record_sync_run(
        self,
        *,
        provider: ExternalProvider,
        group_id: UUID | None,
        status: str,
        processed: int,
        conflicts: int,
        duration_ms: int,
        started_at: datetime,
        completed_at: datetime | None,
        error: str | None,
    ) -> None:
        await self.session.execute(
            insert(sync_runs_table).values(
                id=uuid4(),
                provider=provider.value,
                group_id=group_id,
                status=status,
                processed=processed,
                conflicts=conflicts,
                duration_ms=duration_ms,
                started_at=started_at,
                completed_at=completed_at,
                error=error,
            )
        )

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

    async def isolate_group(self, *, group_id: UUID, reason: str) -> None:
        await self.session.execute(
            update(project_groups_table)
            .where(project_groups_table.c.id == group_id)
            .values(sync_enabled=False, entity_version=await next_entity_version(self.session))
        )

    async def apply_external_task(self, *, task: Task, external_task: ExternalTask) -> Task:
        values: dict[str, object] = {
            "title": external_task.title,
            "description": external_task.description,
            "updated_at": external_task.updated_at,
            "entity_version": await next_entity_version(self.session),
        }
        if external_task.status is not None:
            values["status"] = external_task.status.value

        result = await self.session.execute(
            update(tasks_table)
            .where(tasks_table.c.id == task.id, tasks_table.c.entity_version == task.entity_version)
            .values(**values)
            .returning(
                tasks_table.c.id,
                tasks_table.c.project_id,
                tasks_table.c.title,
                tasks_table.c.description,
                tasks_table.c.status,
                tasks_table.c.column_id,
                tasks_table.c.created_at,
                tasks_table.c.updated_at,
                tasks_table.c.sync_policy,
                tasks_table.c.entity_version,
            )
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise ValidationFailedError(
                details={
                    "task_id": str(task.id),
                    "reason": "task_entity_version_changed_during_sync",
                }
            )
        return _task_from_row(row)

    async def update_link_state(
        self,
        *,
        link: ExternalLink,
        external_task: ExternalTask,
        sync_state: SyncState,
    ) -> ExternalLink:
        result = await self.session.execute(
            update(external_links_table)
            .where(external_links_table.c.id == link.id)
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


@dataclass(slots=True, frozen=True)
class SyncGroupPolicy:
    group_id: UUID
    provider: str | None
    type: ProjectGroupType
    sync_enabled: bool

    @property
    def can_sync(self) -> bool:
        return self.type == ProjectGroupType.EXTERNAL and self.sync_enabled


__all__ = ["SyncGroupPolicy", "SyncRepository"]
