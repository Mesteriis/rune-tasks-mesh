from core.db import Base
from sqlalchemy import Boolean, CheckConstraint, Column, ForeignKey, Index, String, Table
from sqlalchemy import Uuid as SqlUuid

project_groups_table = Table(
    "project_groups",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("name", String(length=200), nullable=False, unique=True),
    Column("group_type", String(length=20), nullable=False, default="local"),
    Column("sync_enabled", Boolean(), nullable=False, default=False),
    CheckConstraint("group_type IN ('external', 'local')", name="project_groups_type_supported"),
    CheckConstraint(
        "(group_type = 'external') OR (sync_enabled = false)",
        name="project_groups_local_sync_disabled",
    ),
)

projects_table = Table(
    "projects",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("group_id", SqlUuid(as_uuid=True), ForeignKey("project_groups.id", ondelete="CASCADE"), nullable=False),
    Column("name", String(length=200), nullable=False),
)
Index("ix_projects_group_id", projects_table.c.group_id)

__all__ = ["project_groups_table", "projects_table"]
