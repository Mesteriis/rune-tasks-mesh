from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from core.db import AsyncRepository, next_entity_version
from core.errors import ResourceNotFoundError
from sqlalchemy import insert, select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backup.infrastructure.tables import system_events_table
from apps.tasks.contracts import TaskColumnCreate, TaskCreate, TaskMove, TaskUpdate
from apps.tasks.domain import SyncPolicy, Task, TaskColumn, TaskStatus
from apps.tasks.infrastructure.tables import task_columns_table, tasks_table


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _task_from_row(row: RowMapping) -> Task:
    return Task(
        id=cast(UUID, row["id"]),
        project_id=cast(UUID, row["project_id"]),
        title=cast(str, row["title"]),
        description=cast(str, row["description"]),
        status=TaskStatus(cast(str, row["status"])),
        column_id=cast(UUID, row["column_id"]),
        created_at=cast(datetime, row["created_at"]),
        updated_at=cast(datetime, row["updated_at"]),
        sync_policy=SyncPolicy(cast(str, row["sync_policy"])),
        entity_version=cast(int, row["entity_version"]),
    )


class TaskRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="TaskRepository")

    async def create_column(self, command: TaskColumnCreate) -> TaskColumn:
        entity_version = await next_entity_version(self.session)
        result = await self.session.execute(
            insert(task_columns_table)
            .values(
                id=uuid4(),
                project_id=command.project_id,
                name=command.name,
                column_order=command.order,
                entity_version=entity_version,
            )
            .returning(
                task_columns_table.c.id,
                task_columns_table.c.project_id,
                task_columns_table.c.name,
                task_columns_table.c.column_order,
            )
        )
        row = result.one()
        return TaskColumn(id=row.id, project_id=row.project_id, name=row.name, order=row.column_order)

    async def create_task(self, command: TaskCreate) -> Task:
        column_id = command.column_id or await self._first_column_id(command.project_id)
        now = _utcnow()
        entity_version = await next_entity_version(self.session)
        result = await self.session.execute(
            insert(tasks_table)
            .values(
                id=uuid4(),
                project_id=command.project_id,
                title=command.title,
                description=command.description,
                status=command.status.value,
                column_id=column_id,
                created_at=now,
                updated_at=now,
                sync_policy=command.sync_policy.value,
                entity_version=entity_version,
            )
            .returning(
                tasks_table.c.id,
                tasks_table.c.project_id,
                tasks_table.c.title,
                tasks_table.c.description,
                tasks_table.c.status,
                tasks_table.c.column_id,
                tasks_table.c.created_at,
                tasks_table.c.updated_at,
                tasks_table.c.sync_policy,
                tasks_table.c.entity_version,
            )
        )
        return _task_from_row(result.mappings().one())

    async def update_task(self, task_id: UUID, command: TaskUpdate) -> Task:
        values: dict[str, object] = {
            "updated_at": _utcnow(),
            "entity_version": await next_entity_version(self.session),
        }
        if command.title is not None:
            values["title"] = command.title
        if command.description is not None:
            values["description"] = command.description
        if command.status is not None:
            values["status"] = command.status.value
        if command.column_id is not None:
            values["column_id"] = command.column_id
        if command.sync_policy is not None:
            values["sync_policy"] = command.sync_policy.value

        result = await self.session.execute(
            update(tasks_table)
            .where(tasks_table.c.id == task_id)
            .values(**values)
            .returning(
                tasks_table.c.id,
                tasks_table.c.project_id,
                tasks_table.c.title,
                tasks_table.c.description,
                tasks_table.c.status,
                tasks_table.c.column_id,
                tasks_table.c.created_at,
                tasks_table.c.updated_at,
                tasks_table.c.sync_policy,
                tasks_table.c.entity_version,
            )
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError(resource="task", details={"task_id": str(task_id)})
        return _task_from_row(row)

    async def move_task(self, task_id: UUID, command: TaskMove) -> Task:
        update_command = TaskUpdate(
            column_id=command.column_id,
            status=command.status,
            title=None,
            description=None,
            sync_policy=None,
        )
        return await self.update_task(task_id, update_command)

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        await self.session.execute(
            insert(system_events_table).values(
                id=uuid4(),
                event_type=event_type,
                payload=payload,
                occurred_at=_utcnow(),
                entity_version=await next_entity_version(self.session),
            )
        )

    async def _first_column_id(self, project_id: UUID) -> UUID:
        result = await self.session.execute(
            select(task_columns_table.c.id)
            .where(task_columns_table.c.project_id == project_id)
            .order_by(task_columns_table.c.column_order)
            .limit(1)
        )
        column_id = result.scalar_one_or_none()
        if column_id is None:
            raise ResourceNotFoundError(resource="task column", details={"project_id": str(project_id)})
        return cast(UUID, column_id)


__all__ = ["TaskRepository"]
