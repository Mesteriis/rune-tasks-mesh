from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from core.db import AsyncRepository
from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from apps.system.infrastructure.tables import queue_jobs_table


def _utcnow() -> datetime:
    return datetime.now(UTC)


class QueueJobRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="QueueJobRepository")

    async def create_queued(
        self,
        *,
        job_id: UUID | None = None,
        queue_name: str,
        job_type: str,
        payload: dict[str, object],
        max_attempts: int,
    ) -> UUID:
        job_id = job_id or uuid4()
        now = _utcnow()
        await self.session.execute(
            insert(queue_jobs_table).values(
                id=job_id,
                queue_name=queue_name,
                job_type=job_type,
                status="queued",
                attempts=0,
                max_attempts=max_attempts,
                payload=payload,
                last_error=None,
                created_at=now,
                updated_at=now,
                next_retry_at=None,
                completed_at=None,
            )
        )
        return job_id

    async def mark_running(
        self,
        *,
        job_id: UUID,
        queue_name: str,
        job_type: str,
        payload: dict[str, object],
        max_attempts: int,
    ) -> int:
        row = await self.session.execute(
            select(queue_jobs_table.c.attempts).where(queue_jobs_table.c.id == job_id).with_for_update()
        )
        attempts = row.scalar_one_or_none()
        now = _utcnow()
        if attempts is None:
            await self.create_queued(
                job_id=job_id,
                queue_name=queue_name,
                job_type=job_type,
                payload=payload,
                max_attempts=max_attempts,
            )
            attempts = 0
        attempts += 1
        await self.session.execute(
            update(queue_jobs_table)
            .where(queue_jobs_table.c.id == job_id)
            .values(status="running", attempts=attempts, last_error=None, updated_at=now, next_retry_at=None)
        )
        return attempts

    async def mark_completed(self, *, job_id: UUID) -> None:
        now = _utcnow()
        await self.session.execute(
            update(queue_jobs_table)
            .where(queue_jobs_table.c.id == job_id)
            .values(status="completed", updated_at=now, completed_at=now, last_error=None, next_retry_at=None)
        )

    async def mark_failed(
        self,
        *,
        job_id: UUID,
        error: str,
        attempts: int,
        max_attempts: int,
        retry_delay_seconds: float,
    ) -> str:
        now = _utcnow()
        status = "dead_letter" if attempts >= max_attempts else "failed"
        next_retry_at = None if status == "dead_letter" else now + timedelta(seconds=retry_delay_seconds)
        await self.session.execute(
            update(queue_jobs_table)
            .where(queue_jobs_table.c.id == job_id)
            .values(status=status, updated_at=now, last_error=error, next_retry_at=next_retry_at)
        )
        return status


__all__ = ["QueueJobRepository"]
