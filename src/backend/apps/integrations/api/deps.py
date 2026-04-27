from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from fastapi import Depends

from apps.integrations.application import IntegrationCommandService, IntegrationQueryService
from apps.integrations.infrastructure import (
    IntegrationEventBusPublisher,
    IntegrationRepository,
    default_integration_registry,
)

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


IntegrationCommandServiceDep = Annotated[IntegrationCommandService, Depends(get_integration_command_service)]
IntegrationQueryServiceDep = Annotated[IntegrationQueryService, Depends(get_integration_query_service)]

__all__ = [
    "IntegrationCommandServiceDep",
    "IntegrationQueryServiceDep",
    "get_integration_command_service",
    "get_integration_query_service",
]

