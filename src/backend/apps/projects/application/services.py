from dataclasses import dataclass

from core.db import BaseAsyncUnitOfWork

from apps.projects.contracts import ProjectCreate, ProjectGroupCreate, ProjectGroupRead, ProjectRead
from apps.projects.infrastructure.repositories import ProjectRepository


@dataclass(slots=True)
class ProjectCommandService:
    uow: BaseAsyncUnitOfWork
    repository: ProjectRepository

    async def create_group(self, command: ProjectGroupCreate) -> ProjectGroupRead:
        group = await self.repository.create_group(command)
        await self.uow.commit()
        return ProjectGroupRead(
            id=group.id,
            name=group.name,
            provider=group.provider,
            type=group.type,
            sync_enabled=group.sync_enabled,
            config=group.config,
        )

    async def create_project(self, command: ProjectCreate) -> ProjectRead:
        project = await self.repository.create_project(command)
        await self.uow.commit()
        return ProjectRead(
            id=project.id,
            group_id=project.group_id,
            name=project.name,
            external_id=project.external_id,
            sync_enabled=project.sync_enabled,
        )


__all__ = ["ProjectCommandService"]
