from core.db import Base
from sqlalchemy import Column, ForeignKey, String, Table
from sqlalchemy import Uuid as SqlUuid

project_groups_table = Table(
    "project_groups",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("name", String(length=200), nullable=False, unique=True),
)

projects_table = Table(
    "projects",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("group_id", SqlUuid(as_uuid=True), ForeignKey("project_groups.id", ondelete="CASCADE"), nullable=False),
    Column("name", String(length=200), nullable=False),
)

__all__ = ["project_groups_table", "projects_table"]
