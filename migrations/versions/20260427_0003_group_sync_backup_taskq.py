"""Add integration group policy, backup runs, and event log.

Revision ID: 20260427_0003
Revises: 20260427_0002
Create Date: 2026-04-27 15:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260427_0003"
down_revision: str | None = "20260427_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("project_groups", sa.Column("group_type", sa.String(length=20), nullable=False, server_default="local"))
    op.add_column("project_groups", sa.Column("sync_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_check_constraint(
        op.f("ck_project_groups_project_groups_type_supported"),
        "project_groups",
        "group_type IN ('external', 'local')",
    )
    op.create_check_constraint(
        op.f("ck_project_groups_project_groups_local_sync_disabled"),
        "project_groups",
        "(group_type = 'external') OR (sync_enabled = false)",
    )
    op.alter_column("project_groups", "group_type", server_default=None)
    op.alter_column("project_groups", "sync_enabled", server_default=None)

    op.create_table(
        "backup_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("backup_path", sa.String(length=1000), nullable=False),
        sa.Column("committed", sa.Boolean(), nullable=False),
        sa.Column("commit_sha", sa.String(length=100), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'failed')",
            name=op.f("ck_backup_runs_backup_runs_status_supported"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backup_runs")),
    )
    op.create_index("ix_backup_runs_started_at", "backup_runs", ["started_at"])
    op.create_index("ix_backup_runs_status", "backup_runs", ["status"])

    op.create_table(
        "system_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_system_events")),
    )
    op.create_index("ix_system_events_event_type", "system_events", ["event_type"])
    op.create_index("ix_system_events_occurred_at", "system_events", ["occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_system_events_occurred_at", table_name="system_events")
    op.drop_index("ix_system_events_event_type", table_name="system_events")
    op.drop_table("system_events")
    op.drop_index("ix_backup_runs_status", table_name="backup_runs")
    op.drop_index("ix_backup_runs_started_at", table_name="backup_runs")
    op.drop_table("backup_runs")
    op.drop_constraint(op.f("ck_project_groups_project_groups_local_sync_disabled"), "project_groups", type_="check")
    op.drop_constraint(op.f("ck_project_groups_project_groups_type_supported"), "project_groups", type_="check")
    op.drop_column("project_groups", "sync_enabled")
    op.drop_column("project_groups", "group_type")
