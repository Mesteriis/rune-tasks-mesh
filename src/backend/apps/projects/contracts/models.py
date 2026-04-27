from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.projects.domain import ProjectGroupType


class ProjectGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    provider: str | None = Field(default=None, min_length=1, max_length=40)
    type: ProjectGroupType = ProjectGroupType.LOCAL
    sync_enabled: bool = False
    config: dict[str, object] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_sync_policy(self) -> "ProjectGroupCreate":
        if self.type == ProjectGroupType.LOCAL and self.sync_enabled:
            msg = "local project groups cannot enable external sync"
            raise ValueError(msg)
        if self.type == ProjectGroupType.LOCAL and self.provider is not None:
            msg = "local project groups cannot declare an external provider"
            raise ValueError(msg)
        if self.type == ProjectGroupType.EXTERNAL and self.provider is None:
            msg = "external project groups must declare an external provider"
            raise ValueError(msg)
        return self


class ProjectCreate(BaseModel):
    group_id: UUID
    name: str = Field(min_length=1, max_length=200)
    external_id: str | None = Field(default=None, min_length=1, max_length=300)
    sync_enabled: bool = False

    @model_validator(mode="after")
    def validate_external_identity(self) -> "ProjectCreate":
        if self.sync_enabled and self.external_id is None:
            msg = "synced projects must declare an external id"
            raise ValueError(msg)
        return self


class ProjectGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    provider: str | None
    type: ProjectGroupType
    sync_enabled: bool
    config: dict[str, object]


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    group_id: UUID
    name: str
    external_id: str | None
    sync_enabled: bool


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
