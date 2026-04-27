from datetime import datetime
from typing import Any, cast
from uuid import UUID

from core.db import AsyncRepository
from redis.asyncio import Redis
from sqlalchemy import func, select, text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backup.domain import BackupRunStatus
from apps.backup.infrastructure.tables import backup_runs_table, system_events_table
from apps.sync.infrastructure.tables import sync_runs_table
from apps.system.contracts import DeadLetterJobRead
from apps.system.infrastructure.tables import queue_jobs_table
from apps.tasks.infrastructure.tables import tasks_table


class SystemHealthRepository(AsyncRepository):
    def __init__(self, session: AsyncSession, *, redis_client: Redis) -> None:
        super().__init__(session, repository_name="SystemHealthRepository")
        self._redis_client = redis_client

    async def ping_database(self) -> None:
        await self.session.execute(text("SELECT 1"))

    async def ping_redis(self) -> None:
        await self._redis_client.ping()

    async def queue_depth(self, queue_name: str) -> int:
        return int(await self._redis_client.xlen(queue_name))

    async def latest_backup_timestamps(self) -> dict[str, datetime | None]:
        latest = await self._safe_scalar(
            select(backup_runs_table.c.completed_at).order_by(backup_runs_table.c.started_at.desc()).limit(1)
        )
        latest_success = await self._safe_scalar(
            select(backup_runs_table.c.completed_at)
            .where(backup_runs_table.c.status == BackupRunStatus.COMPLETED.value)
            .order_by(backup_runs_table.c.completed_at.desc())
            .limit(1)
        )
        latest_failed = await self._safe_scalar(
            select(backup_runs_table.c.completed_at)
            .where(backup_runs_table.c.status == BackupRunStatus.FAILED.value)
            .order_by(backup_runs_table.c.completed_at.desc())
            .limit(1)
        )
        return {
            "last_backup_at": latest,
            "last_successful_backup_at": latest_success,
            "last_failed_backup_at": latest_failed,
        }

    async def latest_sync_at(self) -> datetime | None:
        return cast(
            datetime | None,
            await self._safe_scalar(
                select(sync_runs_table.c.completed_at)
                .where(sync_runs_table.c.completed_at.is_not(None))
                .order_by(sync_runs_table.c.completed_at.desc())
                .limit(1)
            ),
        )

    async def failed_jobs_count(self) -> int:
        count = await self._safe_scalar(
            select(func.count())
            .select_from(queue_jobs_table)
            .where(queue_jobs_table.c.status.in_(("failed", "dead_letter")))
        )
        return count or 0

    async def latest_backup_duration_ms(self) -> int | None:
        return cast(
            int | None,
            await self._safe_scalar(
                select(backup_runs_table.c.duration_ms)
                .where(backup_runs_table.c.duration_ms.is_not(None))
                .order_by(backup_runs_table.c.completed_at.desc())
                .limit(1)
            ),
        )

    async def latest_sync_duration_ms(self) -> int | None:
        return cast(
            int | None,
            await self._safe_scalar(
                select(sync_runs_table.c.duration_ms)
                .where(sync_runs_table.c.completed_at.is_not(None))
                .order_by(sync_runs_table.c.completed_at.desc())
                .limit(1)
            ),
        )

    async def tasks_count(self) -> int:
        return await self._safe_scalar(select(func.count()).select_from(tasks_table), default=0) or 0

    async def events_count(self) -> int:
        return await self._safe_scalar(select(func.count()).select_from(system_events_table), default=0) or 0

    async def latest_backup_status(self) -> str | None:
        return cast(
            str | None,
            await self._safe_scalar(
                select(backup_runs_table.c.status).order_by(backup_runs_table.c.started_at.desc()).limit(1)
            ),
        )

    async def latest_sync_status(self) -> str | None:
        return cast(
            str | None,
            await self._safe_scalar(
                select(sync_runs_table.c.status).order_by(sync_runs_table.c.started_at.desc()).limit(1)
            ),
        )

    async def adapter_statuses(self) -> dict[str, str]:
        try:
            result = await self.session.execute(
                select(sync_runs_table.c.provider, sync_runs_table.c.status)
                .order_by(sync_runs_table.c.provider, sync_runs_table.c.started_at.desc())
                .limit(200)
            )
        except SQLAlchemyError:
            await self.session.rollback()
            return {}

        statuses: dict[str, str] = {}
        for provider, status in result.all():
            provider_name = cast(str, provider)
            if provider_name not in statuses:
                statuses[provider_name] = cast(str, status)
        return statuses

    async def list_dead_letter_jobs(self, *, limit: int = 100) -> tuple[DeadLetterJobRead, ...]:
        try:
            result = await self.session.execute(
                select(queue_jobs_table)
                .where(queue_jobs_table.c.status == "dead_letter")
                .order_by(queue_jobs_table.c.updated_at.desc())
                .limit(limit)
            )
        except SQLAlchemyError:
            await self.session.rollback()
            return ()
        return tuple(_dead_letter_job_from_row(row) for row in result.mappings())

    async def _safe_scalar(self, statement: Any, *, default: Any = None) -> Any:
        try:
            return await self.session.scalar(statement)
        except SQLAlchemyError:
            await self.session.rollback()
            return default


def _dead_letter_job_from_row(row: RowMapping) -> DeadLetterJobRead:
    return DeadLetterJobRead(
        job_id=cast(UUID, row["id"]),
        queue_name=cast(str, row["queue_name"]),
        job_type=cast(str, row["job_type"]),
        attempts=cast(int, row["attempts"]),
        max_attempts=cast(int, row["max_attempts"]),
        last_error=cast(str | None, row["last_error"]),
        payload=dict(cast(dict[str, object], row["payload"])),
        updated_at=cast(datetime, row["updated_at"]),
    )


__all__ = ["SystemHealthRepository"]
