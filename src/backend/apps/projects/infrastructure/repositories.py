from uuid import uuid4

from core.db import AsyncRepository, next_entity_version
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from apps.projects.contracts import ProjectCreate, ProjectGroupCreate
from apps.projects.domain import Project, ProjectGroup, ProjectGroupType
from apps.projects.infrastructure.tables import project_groups_table, projects_table


class ProjectRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="ProjectRepository")

    async def create_group(self, command: ProjectGroupCreate) -> ProjectGroup:
        entity_version = await next_entity_version(self.session)
        result = await self.session.execute(
            insert(project_groups_table)
            .values(
                id=uuid4(),
                name=command.name,
                group_type=command.type.value,
                sync_enabled=command.sync_enabled,
                entity_version=entity_version,
            )
            .returning(
                project_groups_table.c.id,
                project_groups_table.c.name,
                project_groups_table.c.group_type,
                project_groups_table.c.sync_enabled,
            )
        )
        row = result.one()
        return ProjectGroup(
            id=row.id,
            name=row.name,
            type=ProjectGroupType(row.group_type),
            sync_enabled=row.sync_enabled,
        )

    async def create_project(self, command: ProjectCreate) -> Project:
        entity_version = await next_entity_version(self.session)
        result = await self.session.execute(
            insert(projects_table)
            .values(id=uuid4(), group_id=command.group_id, name=command.name, entity_version=entity_version)
            .returning(projects_table.c.id, projects_table.c.group_id, projects_table.c.name)
        )
        row = result.one()
        return Project(id=row.id, group_id=row.group_id, name=row.name)


__all__ = ["ProjectRepository"]
