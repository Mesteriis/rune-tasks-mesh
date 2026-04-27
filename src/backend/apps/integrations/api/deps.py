from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from fastapi import Depends

from apps.integrations.application import (
    IntegrationCommandService,
    IntegrationQueryService,
    McpTaskToolAdapter,
    TelegramBotService,
)
from apps.integrations.infrastructure import (
    IntegrationEventBusPublisher,
    IntegrationRepository,
    TelegramThreadRepository,
    default_integration_registry,
)
from apps.sync.application import SyncCommandService
from apps.sync.domain import SyncMergePolicy
from apps.sync.infrastructure import SyncEventBusPublisher, SyncRepository
from apps.tasks.application import TaskCommandService
from apps.tasks.infrastructure.events import TaskEventBusPublisher
from apps.tasks.infrastructure.repositories import TaskRepository

_UOW_DEP = Depends(get_uow)


def get_integration_command_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> IntegrationCommandService:
    return IntegrationCommandService(
        uow=uow,
        repository=IntegrationRepository(uow.session),
        adapter_registry=default_integration_registry,
        event_publisher=IntegrationEventBusPublisher(),
    )


def get_integration_query_service() -> IntegrationQueryService:
    return IntegrationQueryService(adapter_registry=default_integration_registry)


def get_mcp_task_tool_adapter(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> McpTaskToolAdapter:
    return McpTaskToolAdapter(
        task_commands=TaskCommandService(
            uow=uow,
            repository=TaskRepository(uow.session),
            event_publisher=TaskEventBusPublisher(),
        ),
        sync_commands=SyncCommandService(
            uow=uow,
            repository=SyncRepository(uow.session),
            adapter_registry=default_integration_registry,
            event_publisher=SyncEventBusPublisher(),
            merge_policy=SyncMergePolicy(),
        ),
    )


def get_telegram_bot_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> TelegramBotService:
    task_commands = TaskCommandService(
        uow=uow,
        repository=TaskRepository(uow.session),
        event_publisher=TaskEventBusPublisher(),
    )
    return TelegramBotService(
        uow=uow,
        task_commands=task_commands,
        integration_repository=IntegrationRepository(uow.session),
        thread_repository=TelegramThreadRepository(uow.session),
    )


IntegrationCommandServiceDep = Annotated[IntegrationCommandService, Depends(get_integration_command_service)]
IntegrationQueryServiceDep = Annotated[IntegrationQueryService, Depends(get_integration_query_service)]
McpTaskToolAdapterDep = Annotated[McpTaskToolAdapter, Depends(get_mcp_task_tool_adapter)]
TelegramBotServiceDep = Annotated[TelegramBotService, Depends(get_telegram_bot_service)]

__all__ = [
    "IntegrationCommandServiceDep",
    "IntegrationQueryServiceDep",
    "McpTaskToolAdapterDep",
    "TelegramBotServiceDep",
    "get_integration_command_service",
    "get_integration_query_service",
    "get_mcp_task_tool_adapter",
    "get_telegram_bot_service",
]
