from datetime import UTC, datetime
from uuid import UUID

from apps.backup.contracts import BackupJobEnqueueRead
from apps.sync.contracts import SyncRunRequest
from apps.system.infrastructure import QueueJobRepository
from core.db import BaseAsyncUnitOfWork, get_uow
from core.settings import Settings, get_settings
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from runtime.orchestration.jobs import retry_failed_sync, run_backup, run_sync

router = APIRouter()
backup_jobs_router = APIRouter(prefix="/backup/jobs")
sync_jobs_router = APIRouter(prefix="/sync/jobs")


class SyncJobEnqueueRead(BaseModel):
    enqueued: bool
    queue: str
    job: str
    job_id: UUID


@backup_jobs_router.post(
    "/run",
    response_model=BackupJobEnqueueRead,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["backup:write"],
)
async def enqueue_backup(
    settings: Settings = Depends(get_settings),
    uow: BaseAsyncUnitOfWork = Depends(get_uow),
) -> BackupJobEnqueueRead:
    job_id = await QueueJobRepository(uow.session).create_queued(
        queue_name=settings.broker.taskiq_backup_queue_name,
        job_type="run_backup",
        payload={},
        max_attempts=settings.broker.taskiq_max_retries,
    )
    await uow.commit()
    await run_backup.kiq(str(job_id))
    return BackupJobEnqueueRead(
        enqueued=True,
        queue=settings.broker.taskiq_backup_queue_name,
        job="run_backup",
        job_id=job_id,
    )


@sync_jobs_router.post(
    "/groups/{group_id}/run",
    response_model=SyncJobEnqueueRead,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["sync:write"],
)
async def enqueue_group_sync(
    group_id: UUID,
    payload: SyncRunRequest,
    settings: Settings = Depends(get_settings),
    uow: BaseAsyncUnitOfWork = Depends(get_uow),
) -> SyncJobEnqueueRead:
    job_id = await QueueJobRepository(uow.session).create_queued(
        queue_name=settings.broker.taskiq_sync_queue_name,
        job_type="run_sync",
        payload={"group_id": str(group_id), "since": payload.since.isoformat()},
        max_attempts=settings.broker.taskiq_max_retries,
    )
    await uow.commit()
    await run_sync.kiq(str(group_id), payload.since.isoformat(), str(job_id))
    return SyncJobEnqueueRead(
        enqueued=True, queue=settings.broker.taskiq_sync_queue_name, job="run_sync", job_id=job_id
    )


@sync_jobs_router.post(
    "/retry-failed",
    response_model=SyncJobEnqueueRead,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["sync:write"],
)
async def enqueue_retry_failed_sync(
    settings: Settings = Depends(get_settings),
    uow: BaseAsyncUnitOfWork = Depends(get_uow),
) -> SyncJobEnqueueRead:
    since = datetime.now(UTC)
    job_id = await QueueJobRepository(uow.session).create_queued(
        queue_name=settings.broker.taskiq_sync_queue_name,
        job_type="retry_failed_sync",
        payload={"since": since.isoformat()},
        max_attempts=settings.broker.taskiq_max_retries,
    )
    await uow.commit()
    await retry_failed_sync.kiq(since.isoformat(), str(job_id))
    return SyncJobEnqueueRead(
        enqueued=True,
        queue=settings.broker.taskiq_sync_queue_name,
        job="retry_failed_sync",
        job_id=job_id,
    )


router.include_router(backup_jobs_router)
router.include_router(sync_jobs_router)

__all__ = ["router"]
