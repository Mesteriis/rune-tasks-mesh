from pathlib import Path

from apps.backup.application import BackupRestoreService, LocalBackupWriter
from apps.backup.infrastructure import BackupRepository, GitBackupAdapter, GitBackupSettings

from core.db import SessionUnitOfWork, async_session_scope
from core.settings import Settings


async def restore_latest_backup_on_startup(settings: Settings) -> None:
    async with async_session_scope() as session:
        uow = SessionUnitOfWork(session)
        await BackupRestoreService(
            uow=uow,
            repository=BackupRepository(session),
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
        ).restore_latest_snapshot()


__all__ = ["restore_latest_backup_on_startup"]
