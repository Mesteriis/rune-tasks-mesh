from typing import Any, cast
from uuid import uuid4

import pytest
from apps.backup.application import BackupRestoreService, SnapshotValidationError
from tests.helpers import run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0
        self.rollback_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1

    async def rollback(self) -> None:
        self.rollback_calls += 1


class _FakeRestoreRepository:
    def __init__(self, *, fail_replace: bool = False) -> None:
        self.replaced_snapshot: dict[str, object] | None = None
        self.events: list[tuple[str, dict[str, object]]] = []
        self.rebuilt_indexes = False
        self.fail_replace = fail_replace

    async def replace_from_snapshot(self, snapshot: dict[str, object]) -> None:
        if self.fail_replace:
            msg = "restore interrupted"
            raise RuntimeError(msg)
        self.replaced_snapshot = snapshot

    async def rebuild_indexes(self) -> None:
        self.rebuilt_indexes = True

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        self.events.append((event_type, payload))


class _FakeStorageAdapter:
    def __init__(self, snapshot: dict[str, object]) -> None:
        self.snapshot = snapshot

    async def load_latest_snapshot(self) -> dict[str, object]:
        return self.snapshot

    async def publish_snapshot(self, **_kwargs: object) -> str | None:
        return None


def test_restore_latest_snapshot_validates_and_replaces_database() -> None:
    repository = _FakeRestoreRepository()
    uow = _FakeUow()
    service = BackupRestoreService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        storage_adapter=cast(Any, _FakeStorageAdapter(_raw_snapshot())),
    )

    result = run_async(service.restore_latest_snapshot())

    assert result.restored_groups == 1
    assert result.restored_tasks == 1
    assert repository.replaced_snapshot is not None
    assert repository.rebuilt_indexes is True
    assert repository.events[0][0] == "restore_completed"
    assert uow.commit_calls == 1


def test_restore_rejects_orphan_tasks_before_replacing_database() -> None:
    snapshot = _raw_snapshot()
    snapshot["tasks"]["tasks"][0]["project_id"] = str(uuid4())  # type: ignore[index]
    repository = _FakeRestoreRepository()
    service = BackupRestoreService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        storage_adapter=cast(Any, _FakeStorageAdapter(snapshot)),
    )

    with pytest.raises(SnapshotValidationError, match="orphan task"):
        run_async(service.restore_latest_snapshot())

    assert repository.replaced_snapshot is None
    assert repository.events[0][0] == "restore_failed"


def test_restore_rejects_snapshot_when_event_replay_drifts() -> None:
    snapshot = _raw_snapshot()
    task_file = cast(dict[str, object], snapshot["tasks"])
    event_file = cast(dict[str, object], snapshot["events"])
    task = cast(list[dict[str, object]], task_file["tasks"])[0]
    event_file["events"] = [
        {
            "id": str(uuid4()),
            "event_type": "task_updated",
            "payload": {
                "task_id": task["id"],
                "project_id": task["project_id"],
                "title": "Different replay title",
                "description": task["description"],
                "status": task["status"],
                "column_id": task["column_id"],
                "sync_policy": task["sync_policy"],
                "entity_version": task["entity_version"],
            },
            "occurred_at": "2026-04-27T10:00:00+00:00",
            "entity_version": task["entity_version"],
        }
    ]
    repository = _FakeRestoreRepository()
    service = BackupRestoreService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        storage_adapter=cast(Any, _FakeStorageAdapter(snapshot)),
    )

    with pytest.raises(SnapshotValidationError, match="event replay hash mismatch"):
        run_async(service.restore_latest_snapshot())

    assert repository.replaced_snapshot is None
    assert repository.events[0][0] == "restore_failed"


def test_restore_rolls_back_and_records_failure_when_restore_is_interrupted() -> None:
    repository = _FakeRestoreRepository(fail_replace=True)
    uow = _FakeUow()
    service = BackupRestoreService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        storage_adapter=cast(Any, _FakeStorageAdapter(_raw_snapshot())),
    )

    with pytest.raises(RuntimeError, match="restore interrupted"):
        run_async(service.restore_latest_snapshot())

    assert uow.rollback_calls == 1
    assert repository.rebuilt_indexes is False
    assert repository.events[0][0] == "restore_failed"


def _raw_snapshot() -> dict[str, object]:
    group_id = uuid4()
    project_id = uuid4()
    column_id = uuid4()
    task_id = uuid4()
    snapshot_id = str(uuid4())
    metadata = {
        "snapshot_id": snapshot_id,
        "timestamp": "2026-04-27T10:00:00+00:00",
        "created_at": "2026-04-27T10:00:00+00:00",
        "version": 1,
        "snapshot_version": 8,
    }

    return {
        "manifest": {**metadata, "files": []},
        "groups": {
            **metadata,
            "groups": [
                {
                    "id": str(group_id),
                    "name": "Local Mesh",
                    "provider": None,
                    "group_type": "local",
                    "sync_enabled": False,
                    "config": {},
                    "entity_version": 2,
                }
            ],
        },
        "projects": {
            **metadata,
            "projects": [
                {
                    "id": str(project_id),
                    "group_id": str(group_id),
                    "name": "Runtime",
                    "external_id": None,
                    "sync_enabled": False,
                    "entity_version": 3,
                }
            ],
        },
        "columns": {
            **metadata,
            "columns": [
                {
                    "id": str(column_id),
                    "project_id": str(project_id),
                    "name": "Inbox",
                    "column_order": 0,
                    "entity_version": 4,
                }
            ],
        },
        "tasks": {
            **metadata,
            "tasks": [
                {
                    "id": str(task_id),
                    "project_id": str(project_id),
                    "title": "Restore me",
                    "description": "",
                    "status": "todo",
                    "column_id": str(column_id),
                    "created_at": "2026-04-27T10:00:00+00:00",
                    "updated_at": "2026-04-27T10:00:00+00:00",
                    "sync_policy": "manual",
                    "entity_version": 5,
                }
            ],
        },
        "relations": {**metadata, "relations": []},
        "events": {**metadata, "events": []},
    }
