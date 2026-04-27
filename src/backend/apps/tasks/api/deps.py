from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from core.settings import Settings, get_settings
from fastapi import Depends

from apps.tasks.application.services import TaskCommandService
from apps.tasks.infrastructure.events import TaskEventBusPublisher
from apps.tasks.infrastructure.query_services import TaskQueryService
from apps.tasks.infrastructure.repositories import TaskRepository

_UOW_DEP = Depends(get_uow)
_SETTINGS_DEP = Depends(get_settings)


def get_task_command_service(
    uow: BaseAsyncUnitOfWork = _UOW_DEP,
    settings: Settings = _SETTINGS_DEP,
) -> TaskCommandService:
    return TaskCommandService(
        uow=uow,
        repository=TaskRepository(uow.session),
        event_publisher=TaskEventBusPublisher(),
        settings=settings,
    )


def get_task_query_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> TaskQueryService:
    return TaskQueryService(uow.session)


TaskCommandServiceDep = Annotated[TaskCommandService, Depends(get_task_command_service)]
TaskQueryServiceDep = Annotated[TaskQueryService, Depends(get_task_query_service)]

__all__ = [
    "TaskCommandServiceDep",
    "TaskQueryServiceDep",
    "get_task_command_service",
    "get_task_query_service",
]
