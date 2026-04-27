"""Create task mesh core tables.

Revision ID: 20260427_0002
Revises: 20260326_0001
Create Date: 2026-04-27 13:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260427_0002"
down_revision: str | None = "20260326_0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_groups",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_groups")),
        sa.UniqueConstraint("name", name=op.f("uq_project_groups_name")),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("group_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.ForeignKeyConstraint(["group_id"], ["project_groups.id"], name=op.f("fk_projects_group_id_project_groups"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
    )
    op.create_index("ix_projects_group_id", "projects", ["group_id"])
    op.create_table(
        "task_columns",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("column_order", sa.Integer(), nullable=False),
        sa.CheckConstraint("column_order >= 0", name=op.f("ck_task_columns_task_columns_column_order_non_negative")),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_task_columns_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_columns")),
    )
    op.create_index("ix_task_columns_project_id_order", "task_columns", ["project_id", "column_order"])
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("column_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sync_policy", sa.String(length=40), nullable=False),
        sa.CheckConstraint("status in ('todo', 'in_progress', 'blocked', 'done', 'archived')", name=op.f("ck_tasks_tasks_status_supported")),
        sa.CheckConstraint("sync_policy in ('manual', 'read_only', 'bidirectional')", name=op.f("ck_tasks_tasks_sync_policy_supported")),
        sa.ForeignKeyConstraint(["column_id"], ["task_columns.id"], name=op.f("fk_tasks_column_id_task_columns"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_tasks_project_id_projects"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tasks")),
    )
    op.create_index("ix_tasks_project_id_updated_at", "tasks", ["project_id", "updated_at"])
    op.create_index("ix_tasks_column_id", "tasks", ["column_id"])
    op.create_table(
        "external_links",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("external_id", sa.String(length=300), nullable=False),
        sa.Column("external_url", sa.String(length=1000), nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_state", sa.String(length=40), nullable=False),
        sa.Column("external_snapshot", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "provider in ('jira', 'github', 'gitlab', 'gitea', 'teamcity', 'telegram')",
            name=op.f("ck_external_links_external_links_provider_supported"),
        ),
        sa.CheckConstraint(
            "sync_state in ('ok', 'conflict', 'error')",
            name=op.f("ck_external_links_external_links_sync_state_supported"),
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], name=op.f("fk_external_links_task_id_tasks"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_external_links")),
    )
    op.create_index("ix_external_links_task_id", "external_links", ["task_id"])
    op.create_index(
        "uq_external_links_provider_external_id",
        "external_links",
        ["provider", "external_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_external_links_provider_external_id", table_name="external_links")
    op.drop_index("ix_external_links_task_id", table_name="external_links")
    op.drop_table("external_links")
    op.drop_index("ix_tasks_column_id", table_name="tasks")
    op.drop_index("ix_tasks_project_id_updated_at", table_name="tasks")
    op.drop_table("tasks")
    op.drop_index("ix_task_columns_project_id_order", table_name="task_columns")
    op.drop_table("task_columns")
    op.drop_index("ix_projects_group_id", table_name="projects")
    op.drop_table("projects")
    op.drop_table("project_groups")
