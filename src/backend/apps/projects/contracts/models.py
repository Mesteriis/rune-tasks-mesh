from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProjectGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectCreate(BaseModel):
    group_id: UUID
    name: str = Field(min_length=1, max_length=200)


class ProjectGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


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
    "ProjectGroupWithProjectsRead",
    "ProjectGroupsRead",
    "ProjectRead",
    "ProjectsRead",
]
