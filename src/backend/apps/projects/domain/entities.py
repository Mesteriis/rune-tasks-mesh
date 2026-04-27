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
    provider: str | None
    type: ProjectGroupType
    sync_enabled: bool
    config: dict[str, object]


@dataclass(slots=True, frozen=True)
class Project:
    id: UUID
    group_id: UUID
    name: str
    external_id: str | None
    sync_enabled: bool


__all__ = ["Project", "ProjectGroup", "ProjectGroupType"]
