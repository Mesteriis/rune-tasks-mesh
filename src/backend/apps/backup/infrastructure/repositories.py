from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

from core.db import AsyncRepository, next_entity_version, read_current_entity_version, system_versions_table
from sqlalchemy import Select, delete, insert, select, text, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backup.domain import BackupRun, BackupRunStatus, SystemEvent
from apps.backup.infrastructure.tables import backup_runs_table, system_events_table
from apps.projects.infrastructure.tables import project_groups_table, projects_table
from apps.tasks.infrastructure.tables import external_links_table, task_columns_table, tasks_table

BACKUP_SCHEMA_VERSION = 1


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _backup_run_from_row(row: RowMapping) -> BackupRun:
    return BackupRun(
        id=cast(UUID, row["id"]),
        status=BackupRunStatus(cast(str, row["status"])),
        content_hash=cast(str, row["content_hash"]),
        backup_path=cast(str, row["backup_path"]),
        committed=cast(bool, row["committed"]),
        commit_sha=cast(str | None, row["commit_sha"]),
        snapshot_id=cast(UUID | None, row["snapshot_id"]),
        snapshot_created_at=cast(datetime | None, row["snapshot_created_at"]),
        snapshot_version=cast(int | None, row["snapshot_version"]),
        state_hash=cast(str | None, row["state_hash"]),
        duration_ms=cast(int | None, row["duration_ms"]),
        started_at=cast(datetime, row["started_at"]),
        completed_at=cast(datetime | None, row["completed_at"]),
        error=cast(str | None, row["error"]),
    )


def _event_from_row(row: RowMapping) -> SystemEvent:
    return SystemEvent(
        id=cast(UUID, row["id"]),
        event_type=cast(str, row["event_type"]),
        payload=dict(cast(dict[str, object], row["payload"])),
        occurred_at=cast(datetime, row["occurred_at"]),
    )


class BackupRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="BackupRepository")

    async def export_snapshot(self) -> dict[str, object]:
        await self.session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        snapshot_id = uuid4()
        created_at = _utcnow()
        snapshot_version = await read_current_entity_version(self.session)
        groups = await self._list_rows(select(project_groups_table).order_by(project_groups_table.c.name))
        projects = await self._list_rows(select(projects_table).order_by(projects_table.c.name))
        columns = await self._list_rows(
            select(task_columns_table).order_by(task_columns_table.c.project_id, task_columns_table.c.column_order)
        )
        tasks = await self._list_rows(select(tasks_table).order_by(tasks_table.c.project_id, tasks_table.c.updated_at))
        links = await self._list_rows(select(external_links_table).order_by(external_links_table.c.task_id))
        events = await self._list_rows(select(system_events_table).order_by(system_events_table.c.occurred_at))
        return {
            "version": BACKUP_SCHEMA_VERSION,
            "metadata": {
                "snapshot_id": str(snapshot_id),
                "timestamp": created_at.isoformat(),
                "created_at": created_at.isoformat(),
                "version": BACKUP_SCHEMA_VERSION,
                "snapshot_version": snapshot_version,
            },
            "groups": groups,
            "projects": projects,
            "columns": columns,
            "tasks": tasks,
            "relations": links,
            "events": events,
        }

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
        now = _utcnow()
        result = await self.session.execute(
            insert(backup_runs_table)
            .values(
                id=uuid4(),
                status=BackupRunStatus.RUNNING.value,
                content_hash=content_hash,
                backup_path=backup_path,
                committed=False,
                commit_sha=None,
                snapshot_id=snapshot_id,
                snapshot_created_at=snapshot_created_at,
                snapshot_version=snapshot_version,
                state_hash=state_hash,
                duration_ms=None,
                started_at=now,
                completed_at=None,
                error=None,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def complete_run(
        self,
        *,
        run_id: UUID,
        committed: bool,
        commit_sha: str | None,
        duration_ms: int,
    ) -> BackupRun:
        result = await self.session.execute(
            update(backup_runs_table)
            .where(backup_runs_table.c.id == run_id)
            .values(
                status=BackupRunStatus.COMPLETED.value,
                committed=committed,
                commit_sha=commit_sha,
                duration_ms=duration_ms,
                completed_at=_utcnow(),
                error=None,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def fail_run(self, *, run_id: UUID, error: str, duration_ms: int) -> BackupRun:
        result = await self.session.execute(
            update(backup_runs_table)
            .where(backup_runs_table.c.id == run_id)
            .values(
                status=BackupRunStatus.FAILED.value,
                completed_at=_utcnow(),
                duration_ms=duration_ms,
                error=error,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def corrupt_run(self, *, run_id: UUID, error: str, duration_ms: int) -> BackupRun:
        result = await self.session.execute(
            update(backup_runs_table)
            .where(backup_runs_table.c.id == run_id)
            .values(
                status=BackupRunStatus.CORRUPTED.value,
                completed_at=_utcnow(),
                duration_ms=duration_ms,
                error=error,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def latest_run(self) -> BackupRun | None:
        result = await self.session.execute(
            select(backup_runs_table).order_by(backup_runs_table.c.started_at.desc()).limit(1)
        )
        row = result.mappings().one_or_none()
        return _backup_run_from_row(row) if row is not None else None

    async def latest_successful_hash(self) -> str | None:
        result = await self.session.execute(
            select(backup_runs_table.c.content_hash)
            .where(backup_runs_table.c.status == BackupRunStatus.COMPLETED.value)
            .order_by(backup_runs_table.c.completed_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def latest_successful_run(self) -> BackupRun | None:
        result = await self.session.execute(
            select(backup_runs_table)
            .where(backup_runs_table.c.status == BackupRunStatus.COMPLETED.value)
            .order_by(backup_runs_table.c.completed_at.desc())
            .limit(1)
        )
        row = result.mappings().one_or_none()
        return _backup_run_from_row(row) if row is not None else None

    async def record_event(self, *, event_type: str, payload: Mapping[str, object]) -> SystemEvent:
        result = await self.session.execute(
            insert(system_events_table)
            .values(
                id=uuid4(),
                event_type=event_type,
                payload=dict(payload),
                occurred_at=_utcnow(),
                entity_version=await next_entity_version(self.session),
            )
            .returning(system_events_table)
        )
        return _event_from_row(result.mappings().one())

    async def replace_from_snapshot(self, snapshot: Mapping[str, object]) -> None:
        metadata = cast(Mapping[str, object], snapshot["metadata"])
        groups = cast(list[Mapping[str, object]], snapshot["groups"])
        projects = cast(list[Mapping[str, object]], snapshot["projects"])
        columns = cast(list[Mapping[str, object]], snapshot["columns"])
        tasks = cast(list[Mapping[str, object]], snapshot["tasks"])
        relations = cast(list[Mapping[str, object]], snapshot["relations"])
        events = cast(list[Mapping[str, object]], snapshot["events"])

        await self.session.execute(delete(external_links_table))
        await self.session.execute(delete(tasks_table))
        await self.session.execute(delete(task_columns_table))
        await self.session.execute(delete(projects_table))
        await self.session.execute(delete(project_groups_table))
        await self.session.execute(delete(system_events_table))

        if groups:
            await self.session.execute(insert(project_groups_table), [_restore_group_mapping(row) for row in groups])
        if projects:
            await self.session.execute(insert(projects_table), [_restore_project_mapping(row) for row in projects])
        if columns:
            await self.session.execute(insert(task_columns_table), [_restore_mapping(row) for row in columns])
        if tasks:
            await self.session.execute(insert(tasks_table), [_restore_mapping(row) for row in tasks])
        if relations:
            await self.session.execute(insert(external_links_table), [_restore_mapping(row) for row in relations])
        if events:
            await self.session.execute(insert(system_events_table), [_restore_mapping(row) for row in events])

        snapshot_version = int(str(metadata["snapshot_version"]))
        version_row = await self.session.execute(
            select(system_versions_table.c.id).where(system_versions_table.c.id == 1)
        )
        if version_row.scalar_one_or_none() is None:
            await self.session.execute(insert(system_versions_table).values(id=1, current_version=snapshot_version))
        else:
            await self.session.execute(
                update(system_versions_table)
                .where(system_versions_table.c.id == 1)
                .values(current_version=snapshot_version)
            )

    async def rebuild_indexes(self) -> None:
        for table_name in (
            "project_groups",
            "projects",
            "task_columns",
            "tasks",
            "external_links",
            "system_events",
        ):
            await self.session.execute(text(f"REINDEX TABLE {table_name}"))

    async def _list_rows(self, statement: Select[tuple[Any, ...]]) -> list[dict[str, object]]:
        result = await self.session.execute(statement)
        return [_json_ready_mapping(row) for row in result.mappings()]


def _json_ready_mapping(row: RowMapping) -> dict[str, object]:
    normalized: dict[str, object] = {}
    for key, value in row.items():
        if isinstance(value, UUID):
            normalized[key] = str(value)
        elif isinstance(value, datetime):
            normalized[key] = value.isoformat()
        elif isinstance(value, Mapping):
            normalized[key] = dict(value)
        else:
            normalized[key] = value
    return normalized


def _restore_mapping(row: Mapping[str, object]) -> dict[str, object]:
    restored: dict[str, object] = {}
    for key, value in row.items():
        if value is None:
            restored[key] = None
        elif key.endswith("_at") and isinstance(value, str):
            restored[key] = datetime.fromisoformat(value)
        elif key in {"id", "group_id", "project_id", "column_id", "task_id"} and isinstance(value, str):
            restored[key] = UUID(value)
        else:
            restored[key] = value
    return restored


def _restore_group_mapping(row: Mapping[str, object]) -> dict[str, object]:
    restored = _restore_mapping(row)
    restored.setdefault("provider", None)
    restored.setdefault("config", {})
    return restored


def _restore_project_mapping(row: Mapping[str, object]) -> dict[str, object]:
    restored = _restore_mapping(row)
    restored.setdefault("external_id", None)
    restored.setdefault("sync_enabled", False)
    return restored


__all__ = ["BACKUP_SCHEMA_VERSION", "BackupRepository"]
