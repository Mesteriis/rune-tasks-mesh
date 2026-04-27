from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    ARCHIVED = "archived"


class SyncPolicy(StrEnum):
    MANUAL = "manual"
    READ_ONLY = "read_only"
    BIDIRECTIONAL = "bidirectional"


class ExternalProvider(StrEnum):
    JIRA = "jira"
    GITHUB = "github"
    GITLAB = "gitlab"
    GITEA = "gitea"
    TEAMCITY = "teamcity"
    TELEGRAM = "telegram"


class SyncState(StrEnum):
    OK = "ok"
    CONFLICT = "conflict"
    ERROR = "error"


@dataclass(slots=True, frozen=True)
class TaskColumn:
    id: UUID
    project_id: UUID
    name: str
    order: int


@dataclass(slots=True, frozen=True)
class Task:
    id: UUID
    project_id: UUID
    title: str
    description: str
    status: TaskStatus
    column_id: UUID
    created_at: datetime
    updated_at: datetime
    sync_policy: SyncPolicy
    entity_version: int


@dataclass(slots=True, frozen=True)
class ExternalLink:
    id: UUID
    task_id: UUID
    provider: ExternalProvider
    external_id: str
    external_url: str
    last_sync_at: datetime | None
    sync_state: SyncState
    external_snapshot: dict[str, object]


__all__ = [
    "ExternalLink",
    "ExternalProvider",
    "SyncPolicy",
    "SyncState",
    "Task",
    "TaskColumn",
    "TaskStatus",
]
