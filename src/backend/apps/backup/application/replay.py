import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Any, cast
from uuid import UUID

from apps.backup.contracts import ReplayResultRead, ReplayTaskRead


class EventReplayError(ValueError):
    """Raised when an event stream cannot be applied deterministically."""


@dataclass(slots=True, frozen=True)
class EventReplayService:
    def replay(
        self,
        *,
        snapshot: Mapping[str, object],
        events: Iterable[Mapping[str, object]],
    ) -> ReplayResultRead:
        project_ids = _ids(snapshot, "projects")
        column_ids = _ids(snapshot, "columns")
        tasks = {
            str(row["id"]): _task_from_snapshot(row)
            for row in cast(list[Mapping[str, object]], snapshot.get("tasks", []))
        }

        applied_events = 0
        skipped_events = 0
        for event in sorted(events, key=_event_order_key):
            event_type = str(event.get("event_type", ""))
            payload = cast(Mapping[str, object], event.get("payload", {}))
            if event_type in {"task_created", "task_updated", "task_moved"}:
                _apply_task_event(tasks=tasks, project_ids=project_ids, column_ids=column_ids, payload=payload)
                applied_events += 1
            elif event_type in {
                "sync_completed",
                "backup_completed",
                "restore_completed",
                "conflict_detected",
                "external_update_received",
            }:
                skipped_events += 1
            else:
                skipped_events += 1

        replayed_tasks = tuple(sorted(tasks.values(), key=lambda task: str(task.id)))
        return ReplayResultRead(
            applied_events=applied_events,
            skipped_events=skipped_events,
            tasks_count=len(replayed_tasks),
            state_hash=_state_hash(replayed_tasks),
            tasks=replayed_tasks,
        )


def _apply_task_event(
    *,
    tasks: dict[str, ReplayTaskRead],
    project_ids: set[str],
    column_ids: set[str],
    payload: Mapping[str, object],
) -> None:
    task_id = _required_uuid(payload, "task_id")
    project_id = _required_uuid(payload, "project_id")
    column_id = _required_uuid(payload, "column_id")
    if str(project_id) not in project_ids:
        msg = f"event references missing project {project_id}"
        raise EventReplayError(msg)
    if str(column_id) not in column_ids:
        msg = f"event references missing column {column_id}"
        raise EventReplayError(msg)

    existing = tasks.get(str(task_id))
    next_version = int(cast(int, payload.get("entity_version", 0)))
    if existing is not None and next_version <= existing.entity_version:
        return

    tasks[str(task_id)] = ReplayTaskRead(
        id=task_id,
        project_id=project_id,
        title=str(payload.get("title", existing.title if existing is not None else "")),
        description=str(payload.get("description", existing.description if existing is not None else "")),
        status=str(payload.get("status", existing.status if existing is not None else "todo")),
        column_id=column_id,
        sync_policy=str(payload.get("sync_policy", existing.sync_policy if existing is not None else "manual")),
        entity_version=next_version,
        updated_at=_datetime(payload.get("updated_at", existing.updated_at if existing is not None else None)),
    )


def _ids(snapshot: Mapping[str, object], name: str) -> set[str]:
    return {str(row["id"]) for row in cast(list[Mapping[str, object]], snapshot.get(name, []))}


def _task_from_snapshot(row: Mapping[str, object]) -> ReplayTaskRead:
    return ReplayTaskRead(
        id=UUID(str(row["id"])),
        project_id=UUID(str(row["project_id"])),
        title=str(row["title"]),
        description=str(row.get("description", "")),
        status=str(row["status"]),
        column_id=UUID(str(row["column_id"])),
        sync_policy=str(row.get("sync_policy", "manual")),
        entity_version=int(cast(int, row.get("entity_version", 0))),
        updated_at=_datetime(row["updated_at"]),
    )


def _required_uuid(payload: Mapping[str, object], key: str) -> UUID:
    value = payload.get(key)
    if value is None:
        msg = f"event payload is missing {key}"
        raise EventReplayError(msg)
    return UUID(str(value))


def _datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    msg = "event payload is missing updated_at"
    raise EventReplayError(msg)


def _event_order_key(event: Mapping[str, object]) -> tuple[str, int, str]:
    occurred_at = str(event.get("occurred_at", ""))
    entity_version = int(cast(int, event.get("entity_version", 0)))
    event_id = str(event.get("id", ""))
    return (occurred_at, entity_version, event_id)


def _state_hash(tasks: tuple[ReplayTaskRead, ...]) -> str:
    payload: list[dict[str, Any]] = [task.model_dump(mode="json") for task in tasks]
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


__all__ = ["EventReplayError", "EventReplayService"]
