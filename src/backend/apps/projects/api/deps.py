from typing import Annotated

from core.db import BaseAsyncUnitOfWork, get_uow
from fastapi import Depends

from apps.projects.application.services import ProjectCommandService
from apps.projects.infrastructure.query_services import ProjectQueryService
from apps.projects.infrastructure.repositories import ProjectRepository

_UOW_DEP = Depends(get_uow)


def get_project_command_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> ProjectCommandService:
    return ProjectCommandService(uow=uow, repository=ProjectRepository(uow.session))


def get_project_query_service(uow: BaseAsyncUnitOfWork = _UOW_DEP) -> ProjectQueryService:
    return ProjectQueryService(uow.session)


ProjectCommandServiceDep = Annotated[ProjectCommandService, Depends(get_project_command_service)]
ProjectQueryServiceDep = Annotated[ProjectQueryService, Depends(get_project_query_service)]

__all__ = [
    "ProjectCommandServiceDep",
    "ProjectQueryServiceDep",
    "get_project_command_service",
    "get_project_query_service",
]
