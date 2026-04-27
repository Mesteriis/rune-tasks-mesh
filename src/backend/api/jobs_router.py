from datetime import UTC, datetime
from uuid import UUID

from apps.backup.contracts import BackupJobEnqueueRead
from apps.sync.contracts import SyncRunRequest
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


@backup_jobs_router.post(
    "/run",
    response_model=BackupJobEnqueueRead,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["backup:write"],
)
async def enqueue_backup(settings: Settings = Depends(get_settings)) -> BackupJobEnqueueRead:
    await run_backup.kiq()
    return BackupJobEnqueueRead(enqueued=True, queue=settings.broker.taskiq_backup_queue_name, job="run_backup")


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
) -> SyncJobEnqueueRead:
    await run_sync.kiq(str(group_id), payload.since.isoformat())
    return SyncJobEnqueueRead(enqueued=True, queue=settings.broker.taskiq_sync_queue_name, job="run_sync")


@sync_jobs_router.post(
    "/retry-failed",
    response_model=SyncJobEnqueueRead,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["sync:write"],
)
async def enqueue_retry_failed_sync(settings: Settings = Depends(get_settings)) -> SyncJobEnqueueRead:
    await retry_failed_sync.kiq(datetime.now(UTC).isoformat())
    return SyncJobEnqueueRead(enqueued=True, queue=settings.broker.taskiq_sync_queue_name, job="retry_failed_sync")


router.include_router(backup_jobs_router)
router.include_router(sync_jobs_router)

__all__ = ["router"]
