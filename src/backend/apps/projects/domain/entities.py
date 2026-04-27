from dataclasses import dataclass
from uuid import UUID


@dataclass(slots=True, frozen=True)
class ProjectGroup:
    id: UUID
    name: str


@dataclass(slots=True, frozen=True)
class Project:
    id: UUID
    group_id: UUID
    name: str


__all__ = ["Project", "ProjectGroup"]
