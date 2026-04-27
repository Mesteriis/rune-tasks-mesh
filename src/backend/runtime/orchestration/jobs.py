from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from apps.backup.application import BackupCommandService, BackupOrchestrator, LocalBackupWriter
from apps.backup.infrastructure import BackupEventBusPublisher, BackupRepository, GitBackupAdapter, GitBackupSettings
from apps.integrations.infrastructure import default_integration_registry
from apps.sync.application import SyncCommandService
from apps.sync.domain import SyncConflictStrategy, SyncMergePolicy
from apps.sync.infrastructure import SyncEventBusPublisher, SyncRepository
from apps.system.application import SystemDiagnosticsService
from apps.system.infrastructure import QueueJobRepository
from apps.system.infrastructure.repositories import SystemHealthRepository
from core.bootstrap.system import get_system_redis_client
from core.db import BaseAsyncUnitOfWork, SessionUnitOfWork, async_session_scope
from core.settings import Settings, get_settings

from runtime.orchestration.queues import backup_queue, sync_queue


@backup_queue.task(task_name="run_backup", retry_on_error=True)
async def run_backup(job_id: str | None = None) -> dict[str, object]:
    settings = get_settings()
    job_uuid = _job_uuid(job_id)
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
        job_repository = QueueJobRepository(session)
        attempts = await job_repository.mark_running(
            job_id=job_uuid,
            queue_name=settings.broker.taskiq_backup_queue_name,
            job_type="run_backup",
            payload={},
            max_attempts=settings.broker.taskiq_max_retries,
        )
        await uow.commit()
        if attempts == 0:
            return {"status": "duplicate_ignored", "job_id": str(job_uuid)}
        repository = BackupRepository(session)
        orchestrator = BackupOrchestrator(
            command_service=BackupCommandService(
                uow=uow,
                repository=repository,
                storage_adapter=GitBackupAdapter(
                    settings=GitBackupSettings(
                        enabled=settings.backup.enabled,
                        worktree_path=Path(settings.backup.worktree_path),
                        repository_url=settings.backup.repository_url,
                        branch=settings.backup.branch,
                        author_name=settings.backup.git_author_name,
                        author_email=settings.backup.git_author_email,
                        token=settings.backup.git_token,
                    ),
                    writer=LocalBackupWriter(),
                ),
                settings=settings,
            ),
            event_publisher=BackupEventBusPublisher(),
            repository=repository,
            uow=uow,
        )
        try:
            result = await orchestrator.run_backup(raise_on_failure=True)
        except Exception as exc:
            await _mark_job_failed(
                uow=uow,
                repository=job_repository,
                settings=settings,
                job_id=job_uuid,
                attempts=attempts,
                error=exc,
            )
            raise
        await job_repository.mark_completed(job_id=job_uuid)
        await uow.commit()
        return result.model_dump(mode="json")


@sync_queue.task(task_name="run_sync", retry_on_error=True)
async def run_sync(group_id: str, since: str | None = None, job_id: str | None = None) -> list[dict[str, object]]:
    settings = get_settings()
    since_dt = datetime.fromisoformat(since) if since else datetime.now(UTC)
    job_uuid = _job_uuid(job_id)
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
        job_repository = QueueJobRepository(session)
        attempts = await job_repository.mark_running(
            job_id=job_uuid,
            queue_name=settings.broker.taskiq_sync_queue_name,
            job_type="run_sync",
            payload={"group_id": group_id, "since": since_dt.isoformat()},
            max_attempts=settings.broker.taskiq_max_retries,
        )
        await uow.commit()
        if attempts == 0:
            return []
        service = _sync_service(uow, SyncRepository(session))
        try:
            runs = await service.run_group_sync(
                group_id=UUID(group_id),
                since=since_dt,
                strategy=SyncConflictStrategy.LAST_WRITE_WINS,
            )
        except Exception as exc:
            await _mark_job_failed(
                uow=uow,
                repository=job_repository,
                settings=settings,
                job_id=job_uuid,
                attempts=attempts,
                error=exc,
            )
            raise
        await job_repository.mark_completed(job_id=job_uuid)
        await uow.commit()
        return [run.model_dump(mode="json") for run in runs]


@sync_queue.task(task_name="retry_failed_sync", retry_on_error=True)
async def retry_failed_sync(since: str | None = None, job_id: str | None = None) -> list[dict[str, object]]:
    settings = get_settings()
    since_dt = datetime.fromisoformat(since) if since else datetime.now(UTC)
    job_uuid = _job_uuid(job_id)
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
        job_repository = QueueJobRepository(session)
        attempts = await job_repository.mark_running(
            job_id=job_uuid,
            queue_name=settings.broker.taskiq_sync_queue_name,
            job_type="retry_failed_sync",
            payload={"since": since_dt.isoformat()},
            max_attempts=settings.broker.taskiq_max_retries,
        )
        await uow.commit()
        if attempts == 0:
            return []
        service = _sync_service(uow, SyncRepository(session))
        try:
            runs = await service.retry_failed_sync(since=since_dt)
        except Exception as exc:
            await _mark_job_failed(
                uow=uow,
                repository=job_repository,
                settings=settings,
                job_id=job_uuid,
                attempts=attempts,
                error=exc,
            )
            raise
        await job_repository.mark_completed(job_id=job_uuid)
        await uow.commit()
        return [run.model_dump(mode="json") for run in runs]


@backup_queue.task(task_name="run_diagnostics", retry_on_error=True)
async def run_diagnostics(job_id: str | None = None) -> dict[str, object]:
    settings = get_settings()
    job_uuid = _job_uuid(job_id)
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
        job_repository = QueueJobRepository(session)
        attempts = await job_repository.mark_running(
            job_id=job_uuid,
            queue_name=settings.broker.taskiq_backup_queue_name,
            job_type="run_diagnostics",
            payload={},
            max_attempts=settings.broker.taskiq_max_retries,
        )
        await uow.commit()
        if attempts == 0:
            return {"status": "duplicate_ignored", "job_id": str(job_uuid)}
        service = SystemDiagnosticsService(
            settings=settings,
            uow=uow,
            port=SystemHealthRepository(session, redis_client=get_system_redis_client(settings.db.redis_url)),
        )
        try:
            result = await service.run_self_diagnostics()
        except Exception as exc:
            await _mark_job_failed(
                uow=uow,
                repository=job_repository,
                settings=settings,
                job_id=job_uuid,
                attempts=attempts,
                error=exc,
            )
            raise
        await job_repository.mark_completed(job_id=job_uuid)
        await uow.commit()
        return {
            "state_hash": result.state_hash,
            "invariant_violations": result.invariant_violations,
            "drift_status": result.drift_status,
            "queue_health": result.queue_health,
        }


def _sync_service(uow: SessionUnitOfWork, repository: SyncRepository) -> SyncCommandService:
    settings = get_settings()
    return SyncCommandService(
        uow=uow,
        repository=repository,
        adapter_registry=default_integration_registry,
        event_publisher=SyncEventBusPublisher(),
        merge_policy=SyncMergePolicy(),
        settings=settings,
    )


def _job_uuid(job_id: str | None) -> UUID:
    return UUID(job_id) if job_id else uuid4()


async def _mark_job_failed(
    *,
    uow: BaseAsyncUnitOfWork,
    repository: QueueJobRepository,
    settings: Settings,
    job_id: UUID,
    attempts: int,
    error: Exception,
) -> None:
    await uow.rollback()
    await repository.mark_failed(
        job_id=job_id,
        error=str(error),
        attempts=attempts,
        max_attempts=settings.broker.taskiq_max_retries,
        retry_delay_seconds=_retry_delay_seconds(settings=settings, attempts=attempts),
    )
    await uow.commit()


def _retry_delay_seconds(*, settings: Settings, attempts: int) -> float:
    return float(
        min(
            settings.broker.taskiq_retry_base_delay_seconds * (2 ** max(0, attempts - 1)),
            settings.broker.taskiq_retry_max_delay_seconds,
        )
    )


__all__ = ["backup_queue", "retry_failed_sync", "run_backup", "run_diagnostics", "run_sync", "sync_queue"]
