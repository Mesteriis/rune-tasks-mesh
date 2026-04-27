from pathlib import Path
from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from core.settings import Settings, get_settings
from fastapi import Depends

from apps.backup.application import (
    BackupCommandService,
    BackupOrchestrator,
    BackupQueryService,
    BackupRestoreService,
    LocalBackupWriter,
)
from apps.backup.infrastructure import BackupEventBusPublisher, BackupRepository, GitBackupAdapter, GitBackupSettings

_UOW_DEP = Depends(get_uow)


def _git_backup_settings(settings: Settings) -> GitBackupSettings:
    return GitBackupSettings(
        enabled=settings.backup.enabled,
        worktree_path=Path(settings.backup.worktree_path),
        repository_url=settings.backup.repository_url,
        branch=settings.backup.branch,
        author_name=settings.backup.git_author_name,
        author_email=settings.backup.git_author_email,
        token=settings.backup.git_token,
    )


def get_backup_query_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> BackupQueryService:
    return BackupQueryService(repository=BackupRepository(uow.session))


def get_backup_orchestrator(
    uow: BaseAsyncUnitOfWork = _UOW_DEP,
    settings: Settings = Depends(get_settings),
) -> BackupOrchestrator:
    repository = BackupRepository(uow.session)
    return BackupOrchestrator(
        command_service=BackupCommandService(
            uow=uow,
            repository=repository,
            storage_adapter=GitBackupAdapter(
                settings=_git_backup_settings(settings),
                writer=LocalBackupWriter(),
            ),
            settings=settings,
        ),
        event_publisher=BackupEventBusPublisher(),
        repository=repository,
        uow=uow,
    )


BackupOrchestratorDep = Annotated[BackupOrchestrator, Depends(get_backup_orchestrator)]
BackupQueryServiceDep = Annotated[BackupQueryService, Depends(get_backup_query_service)]


def get_backup_restore_service(
    uow: BaseAsyncUnitOfWork = _UOW_DEP,
    settings: Settings = Depends(get_settings),
) -> BackupRestoreService:
    return BackupRestoreService(
        uow=uow,
        repository=BackupRepository(uow.session),
        storage_adapter=GitBackupAdapter(
            settings=_git_backup_settings(settings),
            writer=LocalBackupWriter(),
        ),
    )


BackupRestoreServiceDep = Annotated[BackupRestoreService, Depends(get_backup_restore_service)]

__all__ = [
    "BackupOrchestratorDep",
    "BackupQueryServiceDep",
    "BackupRestoreServiceDep",
    "get_backup_orchestrator",
    "get_backup_query_service",
    "get_backup_restore_service",
]
