from uuid import UUID

from fastapi import APIRouter, status

from apps.tasks.api.deps import TaskCommandServiceDep, TaskQueryServiceDep
from apps.tasks.contracts import (
    KanbanBoardRead,
    TaskColumnCreate,
    TaskColumnRead,
    TaskColumnsRead,
    TaskCreate,
    TaskMove,
    TaskRead,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks")


@router.get("/board/{project_id}", response_model=KanbanBoardRead, tags=["tasks:read"])
async def read_board(project_id: UUID, query_service: TaskQueryServiceDep) -> KanbanBoardRead:
    return await query_service.get_board(project_id)


@router.get("/columns/{project_id}", response_model=TaskColumnsRead, tags=["tasks:read"])
async def list_columns(project_id: UUID, query_service: TaskQueryServiceDep) -> TaskColumnsRead:
    return TaskColumnsRead(columns=await query_service.list_columns(project_id))


@router.get("/{task_id}", response_model=TaskRead, tags=["tasks:read"])
async def read_task(task_id: UUID, query_service: TaskQueryServiceDep) -> TaskRead:
    return await query_service.get_task(task_id)


@router.post("/columns", response_model=TaskColumnRead, status_code=status.HTTP_201_CREATED, tags=["tasks:write"])
async def create_column(payload: TaskColumnCreate, command_service: TaskCommandServiceDep) -> TaskColumnRead:
    return await command_service.create_column(payload)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED, tags=["tasks:write"])
async def create_task(payload: TaskCreate, command_service: TaskCommandServiceDep) -> TaskRead:
    return await command_service.create_task(payload)


@router.patch("/{task_id}", response_model=TaskRead, tags=["tasks:write"])
async def update_task(task_id: UUID, payload: TaskUpdate, command_service: TaskCommandServiceDep) -> TaskRead:
    return await command_service.update_task(task_id, payload)


@router.post("/{task_id}/move", response_model=TaskRead, tags=["tasks:write"])
async def move_task(task_id: UUID, payload: TaskMove, command_service: TaskCommandServiceDep) -> TaskRead:
    return await command_service.move_task(task_id, payload)


__all__ = ["router"]
