"""Add observability, restore, snapshot, and queue resilience metadata.

Revision ID: 20260427_0004
Revises: 20260427_0003
Create Date: 2026-04-27 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260427_0004"
down_revision: str | None = "20260427_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "system_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_system_versions")),
    )
    op.execute("INSERT INTO system_versions (id, current_version) VALUES (1, 1)")

    for table_name in ("project_groups", "projects", "task_columns", "tasks", "external_links", "system_events"):
        op.add_column(
            table_name,
            sa.Column("entity_version", sa.Integer(), nullable=False, server_default="1"),
        )
        op.alter_column(table_name, "entity_version", server_default=None)

    op.add_column("backup_runs", sa.Column("snapshot_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column("backup_runs", sa.Column("snapshot_created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("backup_runs", sa.Column("snapshot_version", sa.Integer(), nullable=True))
    op.add_column("backup_runs", sa.Column("duration_ms", sa.Integer(), nullable=True))

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("group_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("processed", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    op.create_index("ix_sync_runs_completed_at", "sync_runs", ["completed_at"])
    op.create_index("ix_sync_runs_provider", "sync_runs", ["provider"])
    op.create_index("ix_sync_runs_status", "sync_runs", ["status"])

    op.create_table(
        "queue_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("queue_name", sa.String(length=200), nullable=False),
        sa.Column("job_type", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'dead_letter')",
            name=op.f("ck_queue_jobs_queue_jobs_status_supported"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_queue_jobs")),
    )
    op.create_index("ix_queue_jobs_job_type", "queue_jobs", ["job_type"])
    op.create_index("ix_queue_jobs_queue_status", "queue_jobs", ["queue_name", "status"])
    op.create_index("ix_queue_jobs_status", "queue_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_queue_jobs_status", table_name="queue_jobs")
    op.drop_index("ix_queue_jobs_queue_status", table_name="queue_jobs")
    op.drop_index("ix_queue_jobs_job_type", table_name="queue_jobs")
    op.drop_table("queue_jobs")
    op.drop_index("ix_sync_runs_status", table_name="sync_runs")
    op.drop_index("ix_sync_runs_provider", table_name="sync_runs")
    op.drop_index("ix_sync_runs_completed_at", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_column("backup_runs", "duration_ms")
    op.drop_column("backup_runs", "snapshot_version")
    op.drop_column("backup_runs", "snapshot_created_at")
    op.drop_column("backup_runs", "snapshot_id")
    for table_name in ("system_events", "external_links", "tasks", "task_columns", "projects", "project_groups"):
        op.drop_column(table_name, "entity_version")
    op.drop_table("system_versions")
