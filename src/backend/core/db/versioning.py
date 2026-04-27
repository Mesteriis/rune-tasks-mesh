from sqlalchemy import Column, Integer, Table, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.db.base import Base

SYSTEM_VERSION_ROW_ID = 1

system_versions_table = Table(
    "system_versions",
    Base.metadata,
    Column("id", Integer(), primary_key=True),
    Column("current_version", Integer(), nullable=False),
)


async def next_entity_version(session: AsyncSession) -> int:
    result = await session.execute(
        select(system_versions_table.c.current_version)
        .where(system_versions_table.c.id == SYSTEM_VERSION_ROW_ID)
        .with_for_update()
    )
    current_version = result.scalar_one_or_none()
    if current_version is None:
        await session.execute(
            insert(system_versions_table).values(id=SYSTEM_VERSION_ROW_ID, current_version=SYSTEM_VERSION_ROW_ID)
        )
        return SYSTEM_VERSION_ROW_ID

    next_version = int(current_version) + 1
    await session.execute(
        update(system_versions_table)
        .where(system_versions_table.c.id == SYSTEM_VERSION_ROW_ID)
        .values(current_version=next_version)
    )
    return next_version


async def read_current_entity_version(session: AsyncSession) -> int:
    result = await session.execute(
        select(system_versions_table.c.current_version).where(system_versions_table.c.id == SYSTEM_VERSION_ROW_ID)
    )
    return result.scalar_one_or_none() or SYSTEM_VERSION_ROW_ID


__all__ = [
    "SYSTEM_VERSION_ROW_ID",
    "next_entity_version",
    "read_current_entity_version",
    "system_versions_table",
]
