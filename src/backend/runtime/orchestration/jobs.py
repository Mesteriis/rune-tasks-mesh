from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from apps.backup.application import BackupCommandService, BackupOrchestrator, LocalBackupWriter
from apps.backup.infrastructure import BackupEventBusPublisher, BackupRepository, GitBackupAdapter, GitBackupSettings
from apps.integrations.infrastructure import default_integration_registry
from apps.sync.application import SyncCommandService
from apps.sync.domain import SyncConflictStrategy, SyncMergePolicy
from apps.sync.infrastructure import SyncEventBusPublisher, SyncRepository
from core.db import SessionUnitOfWork, async_session_scope
from core.settings import get_settings

from runtime.orchestration.queues import backup_queue, sync_queue


@backup_queue.task(task_name="run_backup", retry_on_error=True)
async def run_backup() -> dict[str, object]:
    settings = get_settings()
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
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
            ),
            event_publisher=BackupEventBusPublisher(),
            repository=repository,
            uow=uow,
        )
        result = await orchestrator.run_backup(raise_on_failure=True)
        return result.model_dump(mode="json")


@sync_queue.task(task_name="run_sync", retry_on_error=True)
async def run_sync(group_id: str, since: str | None = None) -> list[dict[str, object]]:
    since_dt = datetime.fromisoformat(since) if since else datetime.now(UTC)
    async with async_session_scope() as session:
        service = _sync_service(SessionUnitOfWork(session), SyncRepository(session))
        runs = await service.run_group_sync(
            group_id=UUID(group_id),
            since=since_dt,
            strategy=SyncConflictStrategy.LAST_WRITE_WINS,
        )
        return [run.model_dump(mode="json") for run in runs]


@sync_queue.task(task_name="retry_failed_sync", retry_on_error=True)
async def retry_failed_sync(since: str | None = None) -> list[dict[str, object]]:
    since_dt = datetime.fromisoformat(since) if since else datetime.now(UTC)
    async with async_session_scope() as session:
        service = _sync_service(SessionUnitOfWork(session), SyncRepository(session))
        runs = await service.retry_failed_sync(since=since_dt)
        return [run.model_dump(mode="json") for run in runs]


def _sync_service(uow: SessionUnitOfWork, repository: SyncRepository) -> SyncCommandService:
    return SyncCommandService(
        uow=uow,
        repository=repository,
        adapter_registry=default_integration_registry,
        event_publisher=SyncEventBusPublisher(),
        merge_policy=SyncMergePolicy(),
    )


__all__ = ["backup_queue", "retry_failed_sync", "run_backup", "run_sync", "sync_queue"]
