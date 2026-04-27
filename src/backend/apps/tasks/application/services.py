from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from core.db import BaseAsyncUnitOfWork

from apps.tasks.contracts import TaskColumnCreate, TaskColumnRead, TaskCreate, TaskMove, TaskRead, TaskUpdate
from apps.tasks.domain import TaskEvent, TaskEventPublisher
from apps.tasks.infrastructure.repositories import TaskRepository


@dataclass(slots=True)
class TaskCommandService:
    uow: BaseAsyncUnitOfWork
    repository: TaskRepository
    event_publisher: TaskEventPublisher

    async def create_column(self, command: TaskColumnCreate) -> TaskColumnRead:
        column = await self.repository.create_column(command)
        await self.uow.commit()
        return TaskColumnRead(id=column.id, project_id=column.project_id, name=column.name, order=column.order)

    async def create_task(self, command: TaskCreate) -> TaskRead:
        task = await self.repository.create_task(command)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_created",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload={"title": task.title, "column_id": str(task.column_id)},
            )
        )
        return TaskRead(
            id=task.id,
            project_id=task.project_id,
            title=task.title,
            description=task.description,
            status=task.status,
            column_id=task.column_id,
            created_at=task.created_at,
            updated_at=task.updated_at,
            sync_policy=task.sync_policy,
        )

    async def update_task(self, task_id: UUID, command: TaskUpdate) -> TaskRead:
        task = await self.repository.update_task(task_id, command)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_updated",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload={"updated_at": task.updated_at.isoformat()},
            )
        )
        return TaskRead(
            id=task.id,
            project_id=task.project_id,
            title=task.title,
            description=task.description,
            status=task.status,
            column_id=task.column_id,
            created_at=task.created_at,
            updated_at=task.updated_at,
            sync_policy=task.sync_policy,
        )

    async def move_task(self, task_id: UUID, command: TaskMove) -> TaskRead:
        task = await self.repository.move_task(task_id, command)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_moved",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload={"column_id": str(task.column_id), "status": task.status.value},
            )
        )
        return TaskRead(
            id=task.id,
            project_id=task.project_id,
            title=task.title,
            description=task.description,
            status=task.status,
            column_id=task.column_id,
            created_at=task.created_at,
            updated_at=task.updated_at,
            sync_policy=task.sync_policy,
        )


__all__ = ["TaskCommandService"]
