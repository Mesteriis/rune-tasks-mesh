from datetime import UTC, datetime
from typing import cast

from core.db import AsyncRepository
from sqlalchemy import select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from apps.integrations.domain import ExternalTask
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

    async def apply_external_task(self, *, task: Task, external_task: ExternalTask) -> Task:
        values: dict[str, object] = {
            "title": external_task.title,
            "description": external_task.description,
            "updated_at": external_task.updated_at,
        }
        if external_task.status is not None:
            values["status"] = external_task.status.value

        result = await self.session.execute(
            update(tasks_table)
            .where(tasks_table.c.id == task.id)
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
            )
        )
        return _task_from_row(result.mappings().one())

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


__all__ = ["SyncRepository"]

