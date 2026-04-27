from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

from core.db import AsyncRepository
from sqlalchemy import Select, insert, select, update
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
            "groups": groups,
            "projects": projects,
            "columns": columns,
            "tasks": tasks,
            "relations": links,
            "events": events,
        }

    async def create_run(self, *, content_hash: str, backup_path: str) -> BackupRun:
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
                started_at=now,
                completed_at=None,
                error=None,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def complete_run(self, *, run_id: UUID, committed: bool, commit_sha: str | None) -> BackupRun:
        result = await self.session.execute(
            update(backup_runs_table)
            .where(backup_runs_table.c.id == run_id)
            .values(
                status=BackupRunStatus.COMPLETED.value,
                committed=committed,
                commit_sha=commit_sha,
                completed_at=_utcnow(),
                error=None,
            )
            .returning(backup_runs_table)
        )
        return _backup_run_from_row(result.mappings().one())

    async def fail_run(self, *, run_id: UUID, error: str) -> BackupRun:
        result = await self.session.execute(
            update(backup_runs_table)
            .where(backup_runs_table.c.id == run_id)
            .values(status=BackupRunStatus.FAILED.value, completed_at=_utcnow(), error=error)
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
            .values(id=uuid4(), event_type=event_type, payload=dict(payload), occurred_at=_utcnow())
            .returning(system_events_table)
        )
        return _event_from_row(result.mappings().one())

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


__all__ = ["BACKUP_SCHEMA_VERSION", "BackupRepository"]
