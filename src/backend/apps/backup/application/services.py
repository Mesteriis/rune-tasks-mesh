import asyncio
import json
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import cast
from uuid import UUID

from core.db import BaseAsyncUnitOfWork
from core.settings import Settings

from apps.backup.application.restore import normalize_backup_snapshot
from apps.backup.contracts import BackupRunRead, BackupStatusRead
from apps.backup.domain import BackupEventPublisher, BackupRun, BackupStorageAdapter
from apps.backup.infrastructure.repositories import BACKUP_SCHEMA_VERSION, BackupRepository
from apps.system.application.integrity import InvariantViolation, compute_state_hash, validate_invariants


@dataclass(slots=True)
class BackupCommandService:
    uow: BaseAsyncUnitOfWork
    repository: BackupRepository
    storage_adapter: BackupStorageAdapter
    settings: Settings | None = None

    async def run_backup(self) -> BackupRunRead:
        started_perf = perf_counter()
        snapshot = await self.repository.export_snapshot()
        await self.uow.commit()
        metadata = _snapshot_metadata(snapshot)
        files = _snapshot_files(snapshot)
        content_hash = _hash_snapshot_content(snapshot)
        verified_snapshot = normalize_backup_snapshot(_snapshot_from_files(files))
        state_hash = compute_state_hash(verified_snapshot)
        snapshot_id = UUID(str(metadata["snapshot_id"]))
        snapshot_created_at = datetime.fromisoformat(str(metadata["created_at"]))
        snapshot_version = int(str(metadata["snapshot_version"]))
        snapshot_date = snapshot_created_at.date().isoformat()
        backup_path = f"backup/{snapshot_date}"
        run = await self.repository.create_run(
            content_hash=content_hash,
            backup_path=backup_path,
            snapshot_id=snapshot_id,
            snapshot_created_at=snapshot_created_at,
            snapshot_version=snapshot_version,
            state_hash=state_hash,
        )
        await self.uow.commit()

        try:
            report = validate_invariants(verified_snapshot)
            if not report.ok:
                corrupted = await self.repository.corrupt_run(
                    run_id=run.id,
                    error=_format_invariant_error(report.violations),
                    duration_ms=_duration_ms(started_perf),
                )
                await self.uow.commit()
                raise BackupCorruptionError(corrupted)
            if (
                self.settings is not None
                and self.settings.system.chaos_mode
                and self.settings.system.chaos_interrupt_backup
            ):
                msg = "chaos interrupt backup"
                raise RuntimeError(msg)
            commit_sha = None
            if await self.repository.latest_successful_hash() != content_hash:
                commit_sha = await self.storage_adapter.publish_snapshot(
                    snapshot_hash=content_hash,
                    snapshot_id=str(snapshot_id),
                    snapshot_date=snapshot_date,
                    files=files,
                )
            completed = await self.repository.complete_run(
                run_id=run.id,
                committed=commit_sha is not None,
                commit_sha=commit_sha,
                duration_ms=_duration_ms(started_perf),
            )
            await self.uow.commit()
            return _run_read(completed)
        except Exception as exc:
            if isinstance(exc, BackupCorruptionError):
                raise
            failed = await self.repository.fail_run(
                run_id=run.id, error=str(exc), duration_ms=_duration_ms(started_perf)
            )
            await self.uow.commit()
            raise BackupExecutionError(failed) from exc


@dataclass(slots=True)
class BackupQueryService:
    repository: BackupRepository

    async def read_status(self) -> BackupStatusRead:
        last_run = await self.repository.latest_run()
        last_success = await self.repository.latest_successful_run()
        return BackupStatusRead(
            last_run=_run_read(last_run) if last_run is not None else None,
            status=last_run.status if last_run is not None else None,
            last_backup_at=last_run.completed_at if last_run is not None else None,
            last_success_at=last_success.completed_at if last_success is not None else None,
            last_error=last_run.error if last_run is not None else None,
        )


@dataclass(slots=True)
class BackupOrchestrator:
    command_service: BackupCommandService
    event_publisher: BackupEventPublisher
    repository: BackupRepository
    uow: BaseAsyncUnitOfWork

    async def run_backup(self, *, raise_on_failure: bool = False) -> BackupRunRead:
        try:
            result = await self.command_service.run_backup()
            payload = result.model_dump(mode="json")
            await self.repository.record_event(event_type="backup_completed", payload=payload)
            await self.uow.commit()
            await self.event_publisher.publish_backup_completed(payload)
            return result
        except BackupExecutionError as exc:
            failed = _run_read(exc.run)
            payload = failed.model_dump(mode="json")
            await self.repository.record_event(
                event_type="backup_corruption" if isinstance(exc, BackupCorruptionError) else "backup_failed",
                payload=payload,
            )
            await self.uow.commit()
            if not isinstance(exc, BackupCorruptionError):
                await self.event_publisher.publish_backup_failed(payload)
            if raise_on_failure:
                raise
            return failed


class BackupExecutionError(Exception):
    def __init__(self, run: BackupRun) -> None:
        self.run = run
        super().__init__(run.error or "backup failed")


class BackupCorruptionError(BackupExecutionError):
    pass


def _run_read(run: BackupRun) -> BackupRunRead:
    return BackupRunRead(
        id=run.id,
        status=run.status,
        content_hash=run.content_hash,
        backup_path=run.backup_path,
        committed=run.committed,
        commit_sha=run.commit_sha,
        snapshot_id=run.snapshot_id,
        snapshot_created_at=run.snapshot_created_at,
        snapshot_version=run.snapshot_version,
        state_hash=run.state_hash,
        duration_ms=run.duration_ms,
        started_at=run.started_at,
        completed_at=run.completed_at,
        error=run.error,
    )


def _snapshot_files(snapshot: dict[str, object]) -> dict[str, str]:
    metadata = _snapshot_metadata(snapshot)
    file_metadata = {
        "snapshot_id": metadata["snapshot_id"],
        "timestamp": metadata["timestamp"],
        "created_at": metadata["created_at"],
        "version": int(str(metadata["version"])),
        "snapshot_version": int(str(metadata["snapshot_version"])),
    }
    base = {
        "groups": snapshot["groups"],
        "projects": snapshot["projects"],
        "columns": snapshot["columns"],
        "tasks": snapshot["tasks"],
        "relations": snapshot["relations"],
        "events": snapshot["events"],
    }
    files = {f"{name}.json": _stable_json({**file_metadata, name: payload}) for name, payload in base.items()}
    files["manifest.json"] = _stable_json(
        {
            **file_metadata,
            "files": sorted(files),
        }
    )
    return files


def _hash_files(files: dict[str, str]) -> str:
    digest = sha256()
    for name in sorted(files):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(files[name].encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def _hash_snapshot_content(snapshot: dict[str, object]) -> str:
    content = {
        "groups": snapshot["groups"],
        "projects": snapshot["projects"],
        "columns": snapshot["columns"],
        "tasks": snapshot["tasks"],
        "relations": snapshot["relations"],
        "events": [
            event
            for event in cast(list[dict[str, object]], snapshot["events"])
            if not str(event.get("event_type", "")).startswith("backup_")
        ],
    }
    return sha256(json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _snapshot_metadata(snapshot: dict[str, object]) -> dict[str, object]:
    metadata = dict(cast(dict[str, object], snapshot["metadata"]))
    metadata.setdefault("timestamp", metadata["created_at"])
    return metadata


def _snapshot_from_files(files: dict[str, str]) -> dict[str, object]:
    return {name.removesuffix(".json"): json.loads(content) for name, content in files.items()}


def _format_invariant_error(violations: Iterable[InvariantViolation]) -> str:
    violation_list = list(violations)
    first = violation_list[0]
    return f"backup invariant violation: {first.code} {first.entity} {first.entity_id}"


def _duration_ms(started_perf: float) -> int:
    return max(0, int((perf_counter() - started_perf) * 1000))


def _stable_json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


class LocalBackupWriter:
    async def write_files(self, *, root: Path, snapshot_date: str, files: dict[str, str]) -> Path:
        return await asyncio.to_thread(_write_files_sync, root, snapshot_date, files)


def _write_files_sync(root: Path, snapshot_date: str, files: dict[str, str]) -> Path:
    destination = root / "backup" / snapshot_date
    temporary_destination = root / "backup" / f".{snapshot_date}.tmp"
    if temporary_destination.exists():
        shutil.rmtree(temporary_destination)
    temporary_destination.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (temporary_destination / name).write_text(content, encoding="utf-8")
    if destination.exists():
        shutil.rmtree(destination)
    temporary_destination.replace(destination)
    return destination


__all__ = [
    "BackupCommandService",
    "BackupCorruptionError",
    "BackupExecutionError",
    "BackupOrchestrator",
    "BackupQueryService",
    "LocalBackupWriter",
]
