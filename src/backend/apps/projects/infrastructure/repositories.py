from uuid import uuid4

from core.db import AsyncRepository, next_entity_version
from core.errors import ResourceNotFoundError, ValidationFailedError
from sqlalchemy import insert, select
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
                provider=command.provider,
                group_type=command.type.value,
                sync_enabled=command.sync_enabled,
                config=dict(command.config),
                entity_version=entity_version,
            )
            .returning(
                project_groups_table.c.id,
                project_groups_table.c.name,
                project_groups_table.c.provider,
                project_groups_table.c.group_type,
                project_groups_table.c.sync_enabled,
                project_groups_table.c.config,
            )
        )
        row = result.one()
        return ProjectGroup(
            id=row.id,
            name=row.name,
            provider=row.provider,
            type=ProjectGroupType(row.group_type),
            sync_enabled=row.sync_enabled,
            config=dict(row.config),
        )

    async def create_project(self, command: ProjectCreate) -> Project:
        group_result = await self.session.execute(
            select(project_groups_table.c.id, project_groups_table.c.group_type)
            .where(project_groups_table.c.id == command.group_id)
            .limit(1)
        )
        group = group_result.mappings().one_or_none()
        if group is None:
            raise ResourceNotFoundError(resource="project group", details={"group_id": str(command.group_id)})
        if command.sync_enabled and group["group_type"] == ProjectGroupType.LOCAL.value:
            raise ValidationFailedError(
                details={
                    "group_id": str(command.group_id),
                    "reason": "local_group_projects_cannot_enable_external_sync",
                }
            )
        entity_version = await next_entity_version(self.session)
        result = await self.session.execute(
            insert(projects_table)
            .values(
                id=uuid4(),
                group_id=command.group_id,
                name=command.name,
                external_id=command.external_id,
                sync_enabled=command.sync_enabled,
                entity_version=entity_version,
            )
            .returning(
                projects_table.c.id,
                projects_table.c.group_id,
                projects_table.c.name,
                projects_table.c.external_id,
                projects_table.c.sync_enabled,
            )
        )
        row = result.one()
        return Project(
            id=row.id,
            group_id=row.group_id,
            name=row.name,
            external_id=row.external_id,
            sync_enabled=row.sync_enabled,
        )


__all__ = ["ProjectRepository"]
