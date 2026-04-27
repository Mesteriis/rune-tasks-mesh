from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from core.settings import Settings, get_settings
from fastapi import Depends

from apps.integrations.infrastructure import default_integration_registry
from apps.sync.application import SyncCommandService
from apps.sync.domain import SyncMergePolicy
from apps.sync.infrastructure import SyncEventBusPublisher, SyncRepository

_UOW_DEP = Depends(get_uow)


def get_sync_command_service(
    uow: BaseAsyncUnitOfWork = _UOW_DEP,
    settings: Settings = Depends(get_settings),
) -> SyncCommandService:
    return SyncCommandService(
        uow=uow,
        repository=SyncRepository(uow.session),
        adapter_registry=default_integration_registry,
        event_publisher=SyncEventBusPublisher(),
        merge_policy=SyncMergePolicy(),
        settings=settings,
    )


SyncCommandServiceDep = Annotated[SyncCommandService, Depends(get_sync_command_service)]

__all__ = ["SyncCommandServiceDep", "get_sync_command_service"]
