from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from uuid import UUID

from apps.tasks.domain import ExternalProvider, TaskStatus


def _frozen_snapshot(value: Mapping[str, object] | None = None) -> Mapping[str, object]:
    return MappingProxyType(dict(value or {}))


@dataclass(slots=True, frozen=True)
class ExternalRef:
    provider: ExternalProvider
    external_id: str
    external_url: str
    snapshot: Mapping[str, object] = field(default_factory=_frozen_snapshot)

    def __post_init__(self) -> None:
        object.__setattr__(self, "snapshot", _frozen_snapshot(self.snapshot))


@dataclass(slots=True, frozen=True)
class ExternalTask:
    provider: ExternalProvider
    external_id: str
    external_url: str
    title: str
    description: str
    status: TaskStatus | None
    updated_at: datetime
    snapshot: Mapping[str, object] = field(default_factory=_frozen_snapshot)
    task_id: UUID | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "snapshot", _frozen_snapshot(self.snapshot))


__all__ = ["ExternalRef", "ExternalTask"]
