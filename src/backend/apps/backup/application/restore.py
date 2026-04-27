from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from core.db import BaseAsyncUnitOfWork

from apps.backup.contracts import RestoreResultRead
from apps.backup.domain import BackupStorageAdapter
from apps.backup.infrastructure.repositories import BACKUP_SCHEMA_VERSION, BackupRepository
from apps.system.application.integrity import InvariantViolation, drift_check, validate_invariants

SNAPSHOT_FILES = ("groups", "projects", "columns", "tasks", "relations", "events")


@dataclass(slots=True)
class BackupRestoreService:
    uow: BaseAsyncUnitOfWork
    repository: BackupRepository
    storage_adapter: BackupStorageAdapter

    async def restore_latest_snapshot(self) -> RestoreResultRead:
        try:
            raw_snapshot = await self.storage_adapter.load_latest_snapshot()
            snapshot = normalize_backup_snapshot(raw_snapshot)
            validate_backup_snapshot(snapshot)
            invariant_report = validate_invariants(snapshot)
            if not invariant_report.ok:
                msg = _format_invariant_error(invariant_report.violations)
                raise SnapshotValidationError(msg)
            if _has_task_events(snapshot):
                drift = drift_check(snapshot)
                if not drift.matched:
                    msg = "snapshot event replay hash mismatch"
                    raise SnapshotValidationError(msg)
            await self.repository.replace_from_snapshot(snapshot)
            await self.repository.rebuild_indexes()
            result = _restore_result(snapshot)
            await self.repository.record_event(event_type="restore_completed", payload=result.model_dump(mode="json"))
            await self.uow.commit()
            return result
        except Exception as exc:
            await self.uow.rollback()
            await self.repository.record_event(event_type="restore_failed", payload={"error": str(exc)})
            await self.uow.commit()
            raise


class SnapshotValidationError(ValueError):
    """Raised when a backup snapshot cannot safely restore the local database."""


def _normalize_snapshot(raw_snapshot: Mapping[str, object]) -> dict[str, object]:
    files = {name: cast(Mapping[str, object], raw_snapshot[name]) for name in ("manifest", *SNAPSHOT_FILES)}
    manifest = files["manifest"]
    metadata = _metadata(manifest)
    for name in SNAPSHOT_FILES:
        file_metadata = _metadata(files[name])
        if file_metadata != metadata:
            msg = f"snapshot file metadata mismatch: {name}.json"
            raise SnapshotValidationError(msg)

    return {
        "metadata": metadata,
        "groups": list(cast(list[object], files["groups"]["groups"])),
        "projects": list(cast(list[object], files["projects"]["projects"])),
        "columns": list(cast(list[object], files["columns"]["columns"])),
        "tasks": list(cast(list[object], files["tasks"]["tasks"])),
        "relations": list(cast(list[object], files["relations"]["relations"])),
        "events": list(cast(list[object], files["events"]["events"])),
    }


def normalize_backup_snapshot(raw_snapshot: Mapping[str, object]) -> dict[str, object]:
    return _normalize_snapshot(raw_snapshot)


def validate_backup_snapshot(snapshot: Mapping[str, object]) -> None:
    _validate_snapshot(snapshot)


def _metadata(payload: Mapping[str, object]) -> dict[str, object]:
    try:
        timestamp = payload.get("timestamp")
        created_at = payload.get("created_at")
        if timestamp is None and created_at is None:
            raise KeyError("timestamp")
        canonical_timestamp = str(timestamp if timestamp is not None else created_at)
        metadata = {
            "snapshot_id": str(payload["snapshot_id"]),
            "timestamp": canonical_timestamp,
            "created_at": str(created_at if created_at is not None else timestamp),
            "version": int(cast(int, payload["version"])),
            "snapshot_version": int(cast(int, payload["snapshot_version"])),
        }
    except KeyError as exc:
        msg = f"snapshot metadata is missing {exc.args[0]}"
        raise SnapshotValidationError(msg) from exc
    if metadata["version"] != BACKUP_SCHEMA_VERSION:
        msg = f"unsupported backup schema version: {metadata['version']}"
        raise SnapshotValidationError(msg)
    if metadata["timestamp"] != metadata["created_at"]:
        msg = "snapshot timestamp does not match created_at"
        raise SnapshotValidationError(msg)
    return metadata


def _validate_snapshot(snapshot: Mapping[str, object]) -> None:
    groups = _rows_by_id(snapshot, "groups")
    projects = _rows_by_id(snapshot, "projects")
    columns = _rows_by_id(snapshot, "columns")
    tasks = _rows_by_id(snapshot, "tasks")

    for group in groups.values():
        group_type = group.get("group_type")
        provider = group.get("provider")
        sync_enabled = group.get("sync_enabled")
        if group_type == "local" and (provider is not None or sync_enabled is True):
            msg = f"local group {group.get('id')} cannot declare provider or sync"
            raise SnapshotValidationError(msg)
        if group_type == "external" and provider is None:
            msg = f"external group {group.get('id')} is missing provider"
            raise SnapshotValidationError(msg)
        if not isinstance(group.get("config", {}), Mapping):
            msg = f"group {group.get('id')} config must be an object"
            raise SnapshotValidationError(msg)

    for project in projects.values():
        group_id = project.get("group_id")
        if group_id not in groups:
            msg = f"orphan project {project.get('id')} references missing group {group_id}"
            raise SnapshotValidationError(msg)
        if project.get("sync_enabled") is True and project.get("external_id") is None:
            msg = f"synced project {project.get('id')} is missing external id"
            raise SnapshotValidationError(msg)

    for column in columns.values():
        project_id = column.get("project_id")
        if project_id not in projects:
            msg = f"orphan column {column.get('id')} references missing project {project_id}"
            raise SnapshotValidationError(msg)

    for task in tasks.values():
        project_id = task.get("project_id")
        column_id = task.get("column_id")
        if project_id not in projects:
            msg = f"orphan task {task.get('id')} references missing project {project_id}"
            raise SnapshotValidationError(msg)
        if column_id not in columns:
            msg = f"orphan task {task.get('id')} references missing column {column_id}"
            raise SnapshotValidationError(msg)

    for relation in cast(list[Mapping[str, object]], snapshot["relations"]):
        task_id = relation.get("task_id")
        if task_id not in tasks:
            msg = f"orphan external relation {relation.get('id')} references missing task {task_id}"
            raise SnapshotValidationError(msg)


def _rows_by_id(snapshot: Mapping[str, object], name: str) -> dict[object, Mapping[str, object]]:
    rows = cast(list[Mapping[str, object]], snapshot[name])
    indexed: dict[object, Mapping[str, object]] = {}
    for row in rows:
        row_id = row.get("id")
        if row_id is None:
            msg = f"snapshot {name} row is missing id"
            raise SnapshotValidationError(msg)
        if row_id in indexed:
            msg = f"snapshot {name} contains duplicate id {row_id}"
            raise SnapshotValidationError(msg)
        indexed[row_id] = row
    return indexed


def _restore_result(snapshot: Mapping[str, object]) -> RestoreResultRead:
    metadata = cast(Mapping[str, object], snapshot["metadata"])
    return RestoreResultRead(
        snapshot_id=UUID(str(metadata["snapshot_id"])),
        snapshot_version=int(cast(int, metadata["snapshot_version"])),
        restored_groups=len(cast(list[object], snapshot["groups"])),
        restored_projects=len(cast(list[object], snapshot["projects"])),
        restored_columns=len(cast(list[object], snapshot["columns"])),
        restored_tasks=len(cast(list[object], snapshot["tasks"])),
        restored_relations=len(cast(list[object], snapshot["relations"])),
        restored_events=len(cast(list[object], snapshot["events"])),
    )


def _has_task_events(snapshot: Mapping[str, object]) -> bool:
    return any(
        event.get("event_type") in {"task_created", "task_updated", "task_moved"}
        for event in cast(list[Mapping[str, object]], snapshot["events"])
    )


def _format_invariant_error(violations: Iterable[InvariantViolation]) -> str:
    violation_list = list(violations)
    first = violation_list[0]
    return f"snapshot invariant violation: {first.code} {first.entity} {first.entity_id}"


__all__ = [
    "BackupRestoreService",
    "SnapshotValidationError",
    "normalize_backup_snapshot",
    "validate_backup_snapshot",
]
