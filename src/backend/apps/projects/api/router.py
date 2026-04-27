from fastapi import APIRouter, status

from apps.projects.api.deps import ProjectCommandServiceDep, ProjectQueryServiceDep
from apps.projects.contracts import (
    ProjectCreate,
    ProjectGroupCreate,
    ProjectGroupRead,
    ProjectGroupsRead,
    ProjectRead,
    ProjectsRead,
)

router = APIRouter(prefix="/projects")


@router.get("/groups", response_model=ProjectGroupsRead, tags=["projects:read"])
async def list_project_groups(query_service: ProjectQueryServiceDep) -> ProjectGroupsRead:
    return ProjectGroupsRead(groups=await query_service.list_groups())


@router.post(
    "/groups",
    response_model=ProjectGroupRead,
    status_code=status.HTTP_201_CREATED,
    tags=["projects:write"],
)
async def create_project_group(
    payload: ProjectGroupCreate,
    command_service: ProjectCommandServiceDep,
) -> ProjectGroupRead:
    return await command_service.create_group(payload)


@router.get("", response_model=ProjectsRead, tags=["projects:read"])
async def list_projects(query_service: ProjectQueryServiceDep) -> ProjectsRead:
    return ProjectsRead(projects=await query_service.list_projects())


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED, tags=["projects:write"])
async def create_project(payload: ProjectCreate, command_service: ProjectCommandServiceDep) -> ProjectRead:
    return await command_service.create_project(payload)


__all__ = ["router"]
