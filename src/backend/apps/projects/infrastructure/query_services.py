from collections import defaultdict
from uuid import UUID

from core.db import AsyncQueryService
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.projects.contracts import ProjectGroupWithProjectsRead, ProjectRead
from apps.projects.domain import ProjectGroupType
from apps.projects.infrastructure.tables import project_groups_table, projects_table


class ProjectQueryService(AsyncQueryService):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, service_name="ProjectQueryService")

    async def list_groups(self) -> tuple[ProjectGroupWithProjectsRead, ...]:
        groups_result = await self.session.execute(select(project_groups_table).order_by(project_groups_table.c.name))
        project_result = await self.session.execute(select(projects_table).order_by(projects_table.c.name))

        projects_by_group: dict[UUID, list[ProjectRead]] = defaultdict(list)
        for row in project_result.mappings():
            projects_by_group[row["group_id"]].append(
                ProjectRead(
                    id=row["id"],
                    group_id=row["group_id"],
                    name=row["name"],
                    external_id=row["external_id"],
                    sync_enabled=row["sync_enabled"],
                )
            )

        return tuple(
            ProjectGroupWithProjectsRead(
                id=row["id"],
                name=row["name"],
                provider=row["provider"],
                type=ProjectGroupType(row["group_type"]),
                sync_enabled=row["sync_enabled"],
                config=dict(row["config"]),
                projects=tuple(projects_by_group[row["id"]]),
            )
            for row in groups_result.mappings()
        )

    async def list_projects(self) -> tuple[ProjectRead, ...]:
        result = await self.session.execute(select(projects_table).order_by(projects_table.c.name))
        return tuple(
            ProjectRead(
                id=row["id"],
                group_id=row["group_id"],
                name=row["name"],
                external_id=row["external_id"],
                sync_enabled=row["sync_enabled"],
            )
            for row in result.mappings()
        )

    async def project_exists(self, project_id: UUID) -> bool:
        statement: Select[tuple[UUID]] = select(projects_table.c.id).where(projects_table.c.id == project_id).limit(1)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None


__all__ = ["ProjectQueryService"]
