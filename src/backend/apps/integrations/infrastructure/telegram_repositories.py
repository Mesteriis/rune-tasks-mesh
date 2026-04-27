from core.db import AsyncRepository
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.tasks.contracts import TaskRead
from apps.tasks.domain import ExternalProvider, SyncPolicy, TaskStatus
from apps.tasks.infrastructure.tables import external_links_table, tasks_table


class TelegramThreadRepository(AsyncRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, repository_name="TelegramThreadRepository")

    async def list_thread_tasks(self, thread_key: str) -> tuple[TaskRead, ...]:
        result = await self.session.execute(
            select(tasks_table)
            .join(external_links_table, external_links_table.c.task_id == tasks_table.c.id)
            .where(
                external_links_table.c.provider == ExternalProvider.TELEGRAM.value,
                external_links_table.c.external_id.like(f"{thread_key}:%"),
            )
            .order_by(tasks_table.c.updated_at.desc())
        )
        return tuple(
            TaskRead(
                id=row["id"],
                project_id=row["project_id"],
                title=row["title"],
                description=row["description"],
                status=TaskStatus(row["status"]),
                column_id=row["column_id"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                sync_policy=SyncPolicy(row["sync_policy"]),
                entity_version=row["entity_version"],
            )
            for row in result.mappings()
        )


__all__ = ["TelegramThreadRepository"]
