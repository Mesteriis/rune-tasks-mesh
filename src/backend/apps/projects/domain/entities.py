from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class ProjectGroupType(StrEnum):
    EXTERNAL = "external"
    LOCAL = "local"


@dataclass(slots=True, frozen=True)
class ProjectGroup:
    id: UUID
    name: str
    type: ProjectGroupType
    sync_enabled: bool


@dataclass(slots=True, frozen=True)
class Project:
    id: UUID
    group_id: UUID
    name: str


__all__ = ["Project", "ProjectGroup", "ProjectGroupType"]
