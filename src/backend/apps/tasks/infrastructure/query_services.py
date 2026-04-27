from collections import defaultdict
from uuid import UUID

from core.db import AsyncQueryService
from core.errors import ResourceNotFoundError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.projects.infrastructure.tables import projects_table
from apps.tasks.contracts import ExternalLinkRead, KanbanBoardRead, KanbanColumnRead, TaskColumnRead, TaskRead
from apps.tasks.domain import ExternalProvider, SyncPolicy, SyncState, TaskStatus
from apps.tasks.infrastructure.tables import external_links_table, task_columns_table, tasks_table


class TaskQueryService(AsyncQueryService):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, service_name="TaskQueryService")

    async def get_board(self, project_id: UUID) -> KanbanBoardRead:
        project_result = await self.session.execute(
            select(projects_table.c.id, projects_table.c.name).where(projects_table.c.id == project_id).limit(1)
        )
        project_row = project_result.one_or_none()
        if project_row is None:
            raise ResourceNotFoundError(resource="project", details={"project_id": str(project_id)})

        columns_result = await self.session.execute(
            select(task_columns_table)
            .where(task_columns_table.c.project_id == project_id)
            .order_by(task_columns_table.c.column_order)
        )
        task_result = await self.session.execute(
            select(tasks_table).where(tasks_table.c.project_id == project_id).order_by(tasks_table.c.updated_at.desc())
        )
        tasks = tuple(task_result.mappings())
        task_ids = tuple(row["id"] for row in tasks)
        links_by_task = await self._external_links_by_task(task_ids)

        tasks_by_column: dict[UUID, list[TaskRead]] = defaultdict(list)
        for row in tasks:
            tasks_by_column[row["column_id"]].append(
                TaskRead(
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
                    external_links=tuple(links_by_task[row["id"]]),
                )
            )

        columns = tuple(
            KanbanColumnRead(
                id=row["id"],
                project_id=row["project_id"],
                name=row["name"],
                order=row["column_order"],
                tasks=tuple(tasks_by_column[row["id"]]),
            )
            for row in columns_result.mappings()
        )
        return KanbanBoardRead(project_id=project_row.id, project_name=project_row.name, columns=columns)

    async def get_task(self, task_id: UUID) -> TaskRead:
        result = await self.session.execute(select(tasks_table).where(tasks_table.c.id == task_id).limit(1))
        row = result.mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError(resource="task", details={"task_id": str(task_id)})
        links_by_task = await self._external_links_by_task((task_id,))
        return TaskRead(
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
            external_links=tuple(links_by_task[task_id]),
        )

    async def list_columns(self, project_id: UUID) -> tuple[TaskColumnRead, ...]:
        result = await self.session.execute(
            select(task_columns_table)
            .where(task_columns_table.c.project_id == project_id)
            .order_by(task_columns_table.c.column_order)
        )
        return tuple(
            TaskColumnRead(id=row["id"], project_id=row["project_id"], name=row["name"], order=row["column_order"])
            for row in result.mappings()
        )

    async def _external_links_by_task(self, task_ids: tuple[UUID, ...]) -> dict[UUID, list[ExternalLinkRead]]:
        links_by_task: dict[UUID, list[ExternalLinkRead]] = defaultdict(list)
        if not task_ids:
            return links_by_task

        result = await self.session.execute(
            select(external_links_table).where(external_links_table.c.task_id.in_(task_ids))
        )
        for row in result.mappings():
            links_by_task[row["task_id"]].append(
                ExternalLinkRead(
                    id=row["id"],
                    task_id=row["task_id"],
                    provider=ExternalProvider(row["provider"]),
                    external_id=row["external_id"],
                    external_url=row["external_url"],
                    last_sync_at=row["last_sync_at"],
                    sync_state=SyncState(row["sync_state"]),
                    external_snapshot=dict(row["external_snapshot"]),
                )
            )
        return links_by_task


__all__ = ["TaskQueryService"]
