from core.db import Base
from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, Table, Text
from sqlalchemy import Uuid as SqlUuid

task_columns_table = Table(
    "task_columns",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("project_id", SqlUuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
    Column("name", String(length=120), nullable=False),
    Column("column_order", Integer, nullable=False),
    Column("entity_version", Integer(), nullable=False, default=1),
    CheckConstraint("column_order >= 0", name="task_columns_column_order_non_negative"),
)
Index("ix_task_columns_project_id_order", task_columns_table.c.project_id, task_columns_table.c.column_order)

tasks_table = Table(
    "tasks",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("project_id", SqlUuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
    Column("title", String(length=300), nullable=False),
    Column("description", Text, nullable=False, default=""),
    Column("status", String(length=40), nullable=False),
    Column("column_id", SqlUuid(as_uuid=True), ForeignKey("task_columns.id", ondelete="RESTRICT"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("sync_policy", String(length=40), nullable=False),
    Column("entity_version", Integer(), nullable=False, default=1),
    CheckConstraint(
        "status in ('todo', 'in_progress', 'blocked', 'done', 'archived')",
        name="tasks_status_supported",
    ),
    CheckConstraint(
        "sync_policy in ('manual', 'read_only', 'bidirectional')",
        name="tasks_sync_policy_supported",
    ),
)
Index("ix_tasks_project_id_updated_at", tasks_table.c.project_id, tasks_table.c.updated_at)
Index("ix_tasks_column_id", tasks_table.c.column_id)

external_links_table = Table(
    "external_links",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("task_id", SqlUuid(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
    Column("provider", String(length=40), nullable=False),
    Column("external_id", String(length=300), nullable=False),
    Column("external_url", String(length=1000), nullable=False),
    Column("last_sync_at", DateTime(timezone=True), nullable=True),
    Column("sync_state", String(length=40), nullable=False),
    Column("external_snapshot", JSON, nullable=False),
    Column("entity_version", Integer(), nullable=False, default=1),
    CheckConstraint(
        "provider in ('jira', 'github', 'gitlab', 'gitea', 'teamcity', 'telegram')",
        name="external_links_provider_supported",
    ),
    CheckConstraint(
        "sync_state in ('ok', 'conflict', 'error')",
        name="external_links_sync_state_supported",
    ),
)

Index("ix_external_links_task_id", external_links_table.c.task_id)
Index(
    "uq_external_links_provider_external_id",
    external_links_table.c.provider,
    external_links_table.c.external_id,
    unique=True,
)

__all__ = ["external_links_table", "task_columns_table", "tasks_table"]
