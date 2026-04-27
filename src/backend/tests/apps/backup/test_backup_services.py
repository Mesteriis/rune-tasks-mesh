from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

from apps.backup.application import BackupCommandService, BackupOrchestrator
from apps.backup.domain import BackupRun, BackupRunStatus, SystemEvent
from tests.helpers import build_settings, run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeBackupRepository:
    def __init__(self, snapshot: dict[str, object]) -> None:
        self.snapshot = snapshot
        self.runs: list[BackupRun] = []
        self.events: list[SystemEvent] = []

    async def export_snapshot(self) -> dict[str, object]:
        return self.snapshot

    async def create_run(
        self,
        *,
        content_hash: str,
        backup_path: str,
        snapshot_id: UUID,
        snapshot_created_at: datetime,
        snapshot_version: int,
        state_hash: str,
    ) -> BackupRun:
        run = BackupRun(
            id=uuid4(),
            status=BackupRunStatus.RUNNING,
            content_hash=content_hash,
            backup_path=backup_path,
            committed=False,
            commit_sha=None,
            snapshot_id=snapshot_id,
            snapshot_created_at=snapshot_created_at,
            snapshot_version=snapshot_version,
            state_hash=state_hash,
            duration_ms=None,
            started_at=datetime.now(UTC),
            completed_at=None,
            error=None,
        )
        self.runs.append(run)
        return run

    async def complete_run(
        self,
        *,
        run_id: UUID,
        committed: bool,
        commit_sha: str | None,
        duration_ms: int,
    ) -> BackupRun:
        return self._replace_run(
            run_id,
            status=BackupRunStatus.COMPLETED,
            committed=committed,
            commit_sha=commit_sha,
            duration_ms=duration_ms,
            completed_at=datetime.now(UTC),
            error=None,
        )

    async def corrupt_run(self, *, run_id: UUID, error: str, duration_ms: int) -> BackupRun:
        return self._replace_run(
            run_id,
            status=BackupRunStatus.CORRUPTED,
            committed=False,
            commit_sha=None,
            duration_ms=duration_ms,
            completed_at=datetime.now(UTC),
            error=error,
        )

    async def fail_run(self, *, run_id: UUID, error: str, duration_ms: int) -> BackupRun:
        return self._replace_run(
            run_id,
            status=BackupRunStatus.FAILED,
            committed=False,
            commit_sha=None,
            duration_ms=duration_ms,
            completed_at=datetime.now(UTC),
            error=error,
        )

    async def latest_run(self) -> BackupRun | None:
        return self.runs[-1] if self.runs else None

    async def latest_successful_hash(self) -> str | None:
        for run in reversed(self.runs):
            if run.status == BackupRunStatus.COMPLETED:
                return run.content_hash
        return None

    async def latest_successful_run(self) -> BackupRun | None:
        for run in reversed(self.runs):
            if run.status == BackupRunStatus.COMPLETED:
                return run
        return None

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> SystemEvent:
        event = SystemEvent(id=uuid4(), event_type=event_type, payload=payload, occurred_at=datetime.now(UTC))
        self.events.append(event)
        return event

    def _replace_run(
        self,
        run_id: UUID,
        *,
        status: BackupRunStatus,
        committed: bool,
        commit_sha: str | None,
        duration_ms: int,
        completed_at: datetime,
        error: str | None,
    ) -> BackupRun:
        for index, run in enumerate(self.runs):
            if run.id == run_id:
                updated = BackupRun(
                    id=run.id,
                    status=status,
                    content_hash=run.content_hash,
                    backup_path=run.backup_path,
                    committed=committed,
                    commit_sha=commit_sha,
                    snapshot_id=run.snapshot_id,
                    snapshot_created_at=run.snapshot_created_at,
                    snapshot_version=run.snapshot_version,
                    state_hash=run.state_hash,
                    duration_ms=duration_ms,
                    started_at=run.started_at,
                    completed_at=completed_at,
                    error=error,
                )
                self.runs[index] = updated
                return updated
        msg = f"backup run not found: {run_id}"
        raise AssertionError(msg)


class _FakeStorageAdapter:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[str, str, dict[str, str]]] = []
        self.published_hashes: set[str] = set()

    async def publish_snapshot(
        self,
        *,
        snapshot_hash: str,
        snapshot_id: str,
        snapshot_date: str,
        files: dict[str, str],
    ) -> str | None:
        self.calls.append((snapshot_hash, snapshot_date, files))
        if self.fail:
            msg = "push rejected"
            raise RuntimeError(msg)
        if snapshot_hash in self.published_hashes:
            return None
        self.published_hashes.add(snapshot_hash)
        return "abc123"


class _CapturePublisher:
    def __init__(self) -> None:
        self.completed: list[dict[str, object]] = []
        self.failed: list[dict[str, object]] = []

    async def publish_backup_completed(self, payload: dict[str, object]) -> None:
        self.completed.append(payload)

    async def publish_backup_failed(self, payload: dict[str, object]) -> None:
        self.failed.append(payload)


def _snapshot() -> dict[str, object]:
    return {
        "version": 1,
        "metadata": {
            "snapshot_id": str(uuid4()),
            "timestamp": "2026-04-27T10:00:00+00:00",
            "created_at": "2026-04-27T10:00:00+00:00",
            "version": 1,
            "snapshot_version": 7,
        },
        "groups": [
            {
                "id": "group-1",
                "name": "Local Mesh",
                "provider": None,
                "group_type": "local",
                "sync_enabled": False,
                "config": {},
                "entity_version": 2,
            }
        ],
        "projects": [
            {
                "id": "project-1",
                "group_id": "group-1",
                "name": "Runtime",
                "external_id": None,
                "sync_enabled": False,
                "entity_version": 3,
            }
        ],
        "columns": [
            {
                "id": "column-1",
                "project_id": "project-1",
                "name": "Signal",
                "column_order": 10,
                "entity_version": 4,
            }
        ],
        "tasks": [
            {
                "id": "task-1",
                "project_id": "project-1",
                "title": "Back up events",
                "description": "",
                "status": "todo",
                "column_id": "column-1",
                "created_at": "2026-04-27T10:00:00+00:00",
                "updated_at": "2026-04-27T10:00:00+00:00",
                "sync_policy": "manual",
                "entity_version": 5,
            }
        ],
        "relations": [],
        "events": [],
    }


def test_backup_orchestrator_does_not_publish_duplicate_git_commits_for_identical_data() -> None:
    repository = _FakeBackupRepository(_snapshot())
    storage = _FakeStorageAdapter()
    publisher = _CapturePublisher()
    uow = _FakeUow()
    orchestrator = BackupOrchestrator(
        command_service=BackupCommandService(
            uow=cast(Any, uow),
            repository=cast(Any, repository),
            storage_adapter=cast(Any, storage),
        ),
        event_publisher=cast(Any, publisher),
        repository=cast(Any, repository),
        uow=cast(Any, uow),
    )

    first = run_async(orchestrator.run_backup())
    second = run_async(orchestrator.run_backup())

    assert first.status == BackupRunStatus.COMPLETED
    assert first.committed is True
    assert second.status == BackupRunStatus.COMPLETED
    assert second.committed is False
    assert len(storage.calls) == 1
    assert [event.event_type for event in repository.events] == ["backup_completed", "backup_completed"]
    assert len(publisher.completed) == 2


def test_backup_orchestrator_records_failure_event_without_blocking_caller() -> None:
    repository = _FakeBackupRepository(_snapshot())
    storage = _FakeStorageAdapter(fail=True)
    publisher = _CapturePublisher()
    uow = _FakeUow()
    orchestrator = BackupOrchestrator(
        command_service=BackupCommandService(
            uow=cast(Any, uow),
            repository=cast(Any, repository),
            storage_adapter=cast(Any, storage),
        ),
        event_publisher=cast(Any, publisher),
        repository=cast(Any, repository),
        uow=cast(Any, uow),
    )

    result = run_async(orchestrator.run_backup())

    assert result.status == BackupRunStatus.FAILED
    assert result.error == "push rejected"
    assert [event.event_type for event in repository.events] == ["backup_failed"]
    assert publisher.failed[0]["status"] == BackupRunStatus.FAILED.value


def test_backup_orchestrator_marks_invalid_snapshot_corrupted_without_publishing_failure() -> None:
    snapshot = _snapshot()
    cast(list[dict[str, object]], snapshot["groups"])[0]["sync_enabled"] = True
    repository = _FakeBackupRepository(snapshot)
    storage = _FakeStorageAdapter()
    publisher = _CapturePublisher()
    uow = _FakeUow()
    orchestrator = BackupOrchestrator(
        command_service=BackupCommandService(
            uow=cast(Any, uow),
            repository=cast(Any, repository),
            storage_adapter=cast(Any, storage),
        ),
        event_publisher=cast(Any, publisher),
        repository=cast(Any, repository),
        uow=cast(Any, uow),
    )

    result = run_async(orchestrator.run_backup())

    assert result.status == BackupRunStatus.CORRUPTED
    assert result.error is not None
    assert "backup invariant violation" in result.error
    assert storage.calls == []
    assert [event.event_type for event in repository.events] == ["backup_corruption"]
    assert publisher.failed == []


def test_backup_orchestrator_chaos_interrupt_records_failed_run_before_returning() -> None:
    repository = _FakeBackupRepository(_snapshot())
    storage = _FakeStorageAdapter()
    publisher = _CapturePublisher()
    uow = _FakeUow()
    orchestrator = BackupOrchestrator(
        command_service=BackupCommandService(
            uow=cast(Any, uow),
            repository=cast(Any, repository),
            storage_adapter=cast(Any, storage),
            settings=build_settings(system={"chaos_mode": True, "chaos_interrupt_backup": True}),
        ),
        event_publisher=cast(Any, publisher),
        repository=cast(Any, repository),
        uow=cast(Any, uow),
    )

    result = run_async(orchestrator.run_backup())

    assert result.status == BackupRunStatus.FAILED
    assert result.error == "chaos interrupt backup"
    assert storage.calls == []
    assert [event.event_type for event in repository.events] == ["backup_failed"]
