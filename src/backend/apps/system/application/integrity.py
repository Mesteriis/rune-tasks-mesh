import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, cast
from uuid import UUID

ENTITY_COLLECTIONS = ("groups", "projects", "columns", "tasks", "relations", "events")
TIMESTAMP_KEYS = {"created_at", "updated_at", "occurred_at", "last_sync_at", "snapshot_created_at", "timestamp"}


@dataclass(slots=True, frozen=True)
class InvariantViolation:
    code: str
    entity: str
    entity_id: str | None
    message: str


@dataclass(slots=True, frozen=True)
class InvariantReport:
    checked_at: datetime
    state_hash: str
    violations: tuple[InvariantViolation, ...]

    @property
    def ok(self) -> bool:
        return not self.violations


@dataclass(slots=True, frozen=True)
class DriftCheckResult:
    snapshot_hash: str
    replay_hash: str
    matched: bool
    applied_events: int
    skipped_events: int


@dataclass(slots=True, frozen=True)
class ReplayedState:
    state: dict[str, list[dict[str, object]]]
    applied_events: int
    skipped_events: int


def validate_invariants(state: Mapping[str, object]) -> InvariantReport:
    normalized = normalize_state(state)
    violations: list[InvariantViolation] = []

    groups = _rows_by_id(normalized["groups"], "group", violations)
    projects = _rows_by_id(normalized["projects"], "project", violations)
    columns = _rows_by_id(normalized["columns"], "column", violations)
    tasks = _rows_by_id(normalized["tasks"], "task", violations)
    _rows_by_id(normalized["relations"], "external_link", violations)
    _rows_by_id(normalized["events"], "event", violations)

    _validate_versions(normalized, state, violations)
    _validate_groups(groups, violations)
    _validate_projects(projects, groups, violations)
    _validate_columns(columns, projects, violations)
    _validate_tasks(tasks, projects, columns, violations)
    _validate_relations(normalized["relations"], tasks, violations)
    _validate_duplicate_external_ids(normalized, violations)

    return InvariantReport(
        checked_at=datetime.now(UTC),
        state_hash=compute_state_hash(normalized),
        violations=tuple(violations),
    )


def compute_state_hash(state: Mapping[str, object]) -> str:
    normalized = normalize_state(state)
    payload = {
        name: sorted(
            (_strip_hash_excluded_values(row) for row in normalized[name]),
            key=_stable_sort_key,
        )
        for name in ENTITY_COLLECTIONS
    }
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(serialized.encode("utf-8")).hexdigest()


def drift_check(state: Mapping[str, object]) -> DriftCheckResult:
    normalized = normalize_state(state)
    snapshot_hash = compute_state_hash(normalized)
    replayed = replay_events(normalized, normalized["events"])
    replay_hash = compute_state_hash(replayed.state)
    return DriftCheckResult(
        snapshot_hash=snapshot_hash,
        replay_hash=replay_hash,
        matched=snapshot_hash == replay_hash,
        applied_events=replayed.applied_events,
        skipped_events=replayed.skipped_events,
    )


def replay_events(state: Mapping[str, object], events: Iterable[Mapping[str, object]]) -> ReplayedState:
    normalized = normalize_state(state)
    projects = {str(row["id"]) for row in normalized["projects"] if row.get("id") is not None}
    columns = {str(row["id"]) for row in normalized["columns"] if row.get("id") is not None}
    tasks: dict[str, dict[str, object]] = {}
    applied_events = 0
    skipped_events = 0

    for event in sorted(events, key=_event_order_key):
        event_type = str(event.get("event_type", ""))
        payload = cast(Mapping[str, object], event.get("payload", {}))
        if event_type not in {"task_created", "task_updated", "task_moved"}:
            skipped_events += 1
            continue

        task = _task_from_event_payload(payload, projects=projects, columns=columns)
        task_id = str(task["id"])
        current_version = int(cast(int, tasks.get(task_id, {}).get("entity_version", 0)))
        next_version = int(cast(int, task["entity_version"]))
        if next_version <= current_version:
            skipped_events += 1
            continue
        tasks[task_id] = task
        applied_events += 1

    return ReplayedState(
        state={
            "groups": normalized["groups"],
            "projects": normalized["projects"],
            "columns": normalized["columns"],
            "tasks": list(tasks.values()),
            "relations": normalized["relations"],
            "events": normalized["events"],
        },
        applied_events=applied_events,
        skipped_events=skipped_events,
    )


def normalize_state(state: Mapping[str, object]) -> dict[str, list[dict[str, object]]]:
    return {name: [_json_ready_row(row) for row in _rows(state, name)] for name in ENTITY_COLLECTIONS}


def _rows(state: Mapping[str, object], name: str) -> list[Mapping[str, object]]:
    value = state.get(name, [])
    if isinstance(value, Mapping):
        nested = value.get(name, [])
        return list(cast(Sequence[Mapping[str, object]], nested))
    return list(cast(Sequence[Mapping[str, object]], value))


def _rows_by_id(
    rows: Sequence[Mapping[str, object]],
    entity: str,
    violations: list[InvariantViolation],
) -> dict[str, Mapping[str, object]]:
    indexed: dict[str, Mapping[str, object]] = {}
    for row in rows:
        row_id = row.get("id")
        if row_id is None:
            violations.append(
                InvariantViolation(
                    code="missing_id",
                    entity=entity,
                    entity_id=None,
                    message=f"{entity} row is missing id",
                )
            )
            continue
        key = str(row_id)
        if key in indexed:
            violations.append(
                InvariantViolation(
                    code="duplicate_id",
                    entity=entity,
                    entity_id=key,
                    message=f"{entity} id is duplicated",
                )
            )
        indexed[key] = row
    return indexed


def _validate_groups(groups: Mapping[str, Mapping[str, object]], violations: list[InvariantViolation]) -> None:
    for group_id, group in groups.items():
        group_type = str(group.get("group_type", "local"))
        provider = group.get("provider")
        sync_enabled = group.get("sync_enabled")
        if group_type == "local" and (provider is not None or sync_enabled is True):
            violations.append(
                InvariantViolation(
                    code="local_group_has_external_sync",
                    entity="group",
                    entity_id=group_id,
                    message="local group declares provider or sync",
                )
            )
        if group_type == "external" and provider is None:
            violations.append(
                InvariantViolation(
                    code="external_group_missing_provider",
                    entity="group",
                    entity_id=group_id,
                    message="external group is missing provider",
                )
            )


def _validate_projects(
    projects: Mapping[str, Mapping[str, object]],
    groups: Mapping[str, Mapping[str, object]],
    violations: list[InvariantViolation],
) -> None:
    for project_id, project in projects.items():
        group_id = str(project.get("group_id"))
        group = groups.get(group_id)
        if group is None:
            violations.append(
                InvariantViolation(
                    code="orphan_project",
                    entity="project",
                    entity_id=project_id,
                    message=f"project references missing group {group_id}",
                )
            )
            continue
        if project.get("sync_enabled") is True and project.get("external_id") is None:
            violations.append(
                InvariantViolation(
                    code="synced_project_missing_external_id",
                    entity="project",
                    entity_id=project_id,
                    message="synced project is missing external id",
                )
            )
        if project.get("sync_enabled") is True and group.get("group_type") == "local":
            violations.append(
                InvariantViolation(
                    code="local_project_sync_enabled",
                    entity="project",
                    entity_id=project_id,
                    message="project under local group enables external sync",
                )
            )


def _validate_columns(
    columns: Mapping[str, Mapping[str, object]],
    projects: Mapping[str, Mapping[str, object]],
    violations: list[InvariantViolation],
) -> None:
    for column_id, column in columns.items():
        project_id = str(column.get("project_id"))
        if project_id not in projects:
            violations.append(
                InvariantViolation(
                    code="orphan_column",
                    entity="column",
                    entity_id=column_id,
                    message=f"column references missing project {project_id}",
                )
            )


def _validate_tasks(
    tasks: Mapping[str, Mapping[str, object]],
    projects: Mapping[str, Mapping[str, object]],
    columns: Mapping[str, Mapping[str, object]],
    violations: list[InvariantViolation],
) -> None:
    for task_id, task in tasks.items():
        project_id = str(task.get("project_id"))
        column_id = str(task.get("column_id"))
        if project_id not in projects:
            violations.append(
                InvariantViolation(
                    code="orphan_task",
                    entity="task",
                    entity_id=task_id,
                    message=f"task references missing project {project_id}",
                )
            )
        column = columns.get(column_id)
        if column is None:
            violations.append(
                InvariantViolation(
                    code="orphan_task_column",
                    entity="task",
                    entity_id=task_id,
                    message=f"task references missing column {column_id}",
                )
            )
        elif str(column.get("project_id")) != project_id:
            violations.append(
                InvariantViolation(
                    code="task_column_project_mismatch",
                    entity="task",
                    entity_id=task_id,
                    message="task column belongs to a different project",
                )
            )


def _validate_relations(
    relations: Sequence[Mapping[str, object]],
    tasks: Mapping[str, Mapping[str, object]],
    violations: list[InvariantViolation],
) -> None:
    for relation in relations:
        relation_id = str(relation.get("id")) if relation.get("id") is not None else None
        task_id = str(relation.get("task_id"))
        if task_id not in tasks:
            violations.append(
                InvariantViolation(
                    code="orphan_external_link",
                    entity="external_link",
                    entity_id=relation_id,
                    message=f"external link references missing task {task_id}",
                )
            )


def _validate_duplicate_external_ids(
    normalized: Mapping[str, Sequence[Mapping[str, object]]],
    violations: list[InvariantViolation],
) -> None:
    relation_keys: set[tuple[str, str]] = set()
    for relation in normalized["relations"]:
        provider = relation.get("provider")
        external_id = relation.get("external_id")
        if provider is None or external_id is None:
            continue
        key = (str(provider), str(external_id))
        if key in relation_keys:
            violations.append(
                InvariantViolation(
                    code="duplicate_external_id",
                    entity="external_link",
                    entity_id=str(external_id),
                    message=f"duplicate external id for provider {provider}",
                )
            )
        relation_keys.add(key)

    project_keys: set[tuple[str, str]] = set()
    for project in normalized["projects"]:
        group_id = project.get("group_id")
        external_id = project.get("external_id")
        if group_id is None or external_id is None:
            continue
        key = (str(group_id), str(external_id))
        if key in project_keys:
            violations.append(
                InvariantViolation(
                    code="duplicate_project_external_id",
                    entity="project",
                    entity_id=str(project.get("id")),
                    message=f"duplicate project external id {external_id} in group {group_id}",
                )
            )
        project_keys.add(key)


def _validate_versions(
    normalized: Mapping[str, Sequence[Mapping[str, object]]],
    state: Mapping[str, object],
    violations: list[InvariantViolation],
) -> None:
    metadata = cast(Mapping[str, object], state.get("metadata", {}))
    snapshot_version = metadata.get("snapshot_version")
    max_allowed = int(str(snapshot_version)) if snapshot_version is not None else None

    for collection, rows in normalized.items():
        for row in rows:
            version = row.get("entity_version")
            if version is None:
                continue
            version_int = int(cast(int, version))
            entity_id = str(row.get("id")) if row.get("id") is not None else None
            if version_int <= 0:
                violations.append(
                    InvariantViolation(
                        code="invalid_entity_version",
                        entity=collection,
                        entity_id=entity_id,
                        message="entity_version must be positive",
                    )
                )
            if max_allowed is not None and version_int > max_allowed:
                violations.append(
                    InvariantViolation(
                        code="entity_version_ahead_of_snapshot",
                        entity=collection,
                        entity_id=entity_id,
                        message="entity_version exceeds snapshot_version",
                    )
                )

    previous_event_version = 0
    for event in sorted(normalized["events"], key=_event_order_key):
        version = int(cast(int, event.get("entity_version", 0)))
        if version and version < previous_event_version:
            violations.append(
                InvariantViolation(
                    code="event_version_regression",
                    entity="event",
                    entity_id=str(event.get("id")),
                    message="event entity_version regressed",
                )
            )
        previous_event_version = max(previous_event_version, version)


def _task_from_event_payload(
    payload: Mapping[str, object],
    *,
    projects: set[str],
    columns: set[str],
) -> dict[str, object]:
    task_id = _required_uuid(payload, "task_id")
    project_id = _required_uuid(payload, "project_id")
    column_id = _required_uuid(payload, "column_id")
    if str(project_id) not in projects:
        msg = f"event references missing project {project_id}"
        raise ValueError(msg)
    if str(column_id) not in columns:
        msg = f"event references missing column {column_id}"
        raise ValueError(msg)
    return {
        "id": str(task_id),
        "project_id": str(project_id),
        "title": str(payload.get("title", "")),
        "description": str(payload.get("description", "")),
        "status": str(payload.get("status", "todo")),
        "column_id": str(column_id),
        "sync_policy": str(payload.get("sync_policy", "manual")),
        "entity_version": int(cast(int, payload.get("entity_version", 0))),
    }


def _required_uuid(payload: Mapping[str, object], key: str) -> UUID:
    value = payload.get(key)
    if value is None:
        msg = f"event payload is missing {key}"
        raise ValueError(msg)
    return UUID(str(value))


def _event_order_key(event: Mapping[str, object]) -> tuple[str, int, str]:
    return (
        str(event.get("occurred_at", "")),
        int(cast(int, event.get("entity_version", 0))),
        str(event.get("id", "")),
    )


def _stable_sort_key(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _strip_hash_excluded_values(value: object, *, parent_key: str | None = None) -> object:
    if isinstance(value, Mapping):
        return {
            str(key): _strip_hash_excluded_values(child, parent_key=str(key))
            for key, child in value.items()
            if not _is_timestamp_key(str(key))
        }
    if isinstance(value, (list, tuple)):
        return [_strip_hash_excluded_values(item, parent_key=parent_key) for item in value]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return None
    return value


def _is_timestamp_key(key: str) -> bool:
    return key in TIMESTAMP_KEYS or key.endswith("_at")


def _json_ready_row(row: Mapping[str, object]) -> dict[str, object]:
    ready: dict[str, object] = {}
    for key, value in row.items():
        if isinstance(value, UUID):
            ready[key] = str(value)
        elif isinstance(value, datetime):
            ready[key] = value.isoformat()
        elif isinstance(value, Mapping):
            ready[key] = _json_ready_row(value)
        elif isinstance(value, (list, tuple)):
            ready[key] = [
                _json_ready_row(item) if isinstance(item, Mapping) else item for item in cast(Sequence[object], value)
            ]
        else:
            ready[key] = value
    return ready


__all__ = [
    "DriftCheckResult",
    "InvariantReport",
    "InvariantViolation",
    "ReplayedState",
    "compute_state_hash",
    "drift_check",
    "normalize_state",
    "replay_events",
    "validate_invariants",
]
