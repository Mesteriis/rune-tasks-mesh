from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.projects.domain import ProjectGroupType


class ProjectGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: ProjectGroupType = ProjectGroupType.LOCAL
    sync_enabled: bool = False

    @model_validator(mode="after")
    def validate_sync_policy(self) -> "ProjectGroupCreate":
        if self.type == ProjectGroupType.LOCAL and self.sync_enabled:
            msg = "local project groups cannot enable external sync"
            raise ValueError(msg)
        return self


class ProjectCreate(BaseModel):
    group_id: UUID
    name: str = Field(min_length=1, max_length=200)


class ProjectGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: ProjectGroupType
    sync_enabled: bool


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    group_id: UUID
    name: str


class ProjectGroupWithProjectsRead(ProjectGroupRead):
    projects: tuple[ProjectRead, ...] = ()


class ProjectGroupsRead(BaseModel):
    groups: tuple[ProjectGroupWithProjectsRead, ...]


class ProjectsRead(BaseModel):
    projects: tuple[ProjectRead, ...]


__all__ = [
    "ProjectCreate",
    "ProjectGroupCreate",
    "ProjectGroupRead",
    "ProjectGroupType",
    "ProjectGroupWithProjectsRead",
    "ProjectGroupsRead",
    "ProjectRead",
    "ProjectsRead",
]
