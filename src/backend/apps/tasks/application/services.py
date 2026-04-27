from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from core.db import BaseAsyncUnitOfWork
from core.settings import Settings

from apps.tasks.contracts import TaskColumnCreate, TaskColumnRead, TaskCreate, TaskMove, TaskRead, TaskUpdate
from apps.tasks.domain import Task, TaskEvent, TaskEventPublisher
from apps.tasks.infrastructure.repositories import TaskRepository


@dataclass(slots=True)
class TaskCommandService:
    uow: BaseAsyncUnitOfWork
    repository: TaskRepository
    event_publisher: TaskEventPublisher
    settings: Settings | None = None

    async def create_column(self, command: TaskColumnCreate) -> TaskColumnRead:
        column = await self.repository.create_column(command)
        await self.uow.commit()
        return TaskColumnRead(id=column.id, project_id=column.project_id, name=column.name, order=column.order)

    async def create_task(self, command: TaskCreate) -> TaskRead:
        task = await self.repository.create_task(command)
        event_payload = _task_event_payload(task)
        await self._record_task_event(event_type="task_created", payload=event_payload)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_created",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload=event_payload,
            )
        )
        return _task_read(task)

    async def update_task(self, task_id: UUID, command: TaskUpdate) -> TaskRead:
        task = await self.repository.update_task(task_id, command)
        event_payload = _task_event_payload(task)
        await self._record_task_event(event_type="task_updated", payload=event_payload)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_updated",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload=event_payload,
            )
        )
        return _task_read(task)

    async def move_task(self, task_id: UUID, command: TaskMove) -> TaskRead:
        task = await self.repository.move_task(task_id, command)
        event_payload = _task_event_payload(task)
        await self._record_task_event(event_type="task_moved", payload=event_payload)
        await self.uow.commit()
        await self.event_publisher.publish(
            TaskEvent(
                name="task_moved",
                task_id=task.id,
                project_id=task.project_id,
                occurred_at=datetime.now(UTC),
                payload=event_payload,
            )
        )
        return _task_read(task)

    async def _record_task_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        if self.settings is not None and self.settings.system.chaos_mode and self.settings.system.chaos_drop_events:
            await self.repository.record_event(
                event_type="chaos_event_dropped",
                payload={
                    "dropped_event_type": event_type,
                    "task_id": payload.get("task_id"),
                    "entity_version": payload.get("entity_version"),
                },
            )
            return
        await self.repository.record_event(event_type=event_type, payload=payload)


def _task_read(task: Task) -> TaskRead:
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
        entity_version=task.entity_version,
    )


def _task_event_payload(task: Task) -> dict[str, object]:
    return {
        "task_id": str(task.id),
        "project_id": str(task.project_id),
        "title": task.title,
        "description": task.description,
        "status": task.status.value,
        "column_id": str(task.column_id),
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
        "sync_policy": task.sync_policy.value,
        "entity_version": task.entity_version,
    }


__all__ = ["TaskCommandService"]
