from core.db import Base
from sqlalchemy import JSON, Boolean, CheckConstraint, Column, DateTime, Index, Integer, String, Table, Text
from sqlalchemy import Uuid as SqlUuid

backup_runs_table = Table(
    "backup_runs",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("status", String(length=20), nullable=False),
    Column("content_hash", String(length=64), nullable=False),
    Column("backup_path", String(length=1000), nullable=False),
    Column("committed", Boolean(), nullable=False),
    Column("commit_sha", String(length=100), nullable=True),
    Column("snapshot_id", SqlUuid(as_uuid=True), nullable=True),
    Column("snapshot_created_at", DateTime(timezone=True), nullable=True),
    Column("snapshot_version", Integer(), nullable=True),
    Column("state_hash", String(length=64), nullable=True),
    Column("duration_ms", Integer(), nullable=True),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("completed_at", DateTime(timezone=True), nullable=True),
    Column("error", Text(), nullable=True),
    CheckConstraint(
        "status IN ('running', 'completed', 'failed', 'corrupted')",
        name="backup_runs_status_supported",
    ),
)
Index("ix_backup_runs_started_at", backup_runs_table.c.started_at)
Index("ix_backup_runs_status", backup_runs_table.c.status)

system_events_table = Table(
    "system_events",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("event_type", String(length=120), nullable=False),
    Column("payload", JSON(), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("entity_version", Integer(), nullable=False, default=1),
)
Index("ix_system_events_event_type", system_events_table.c.event_type)
Index("ix_system_events_occurred_at", system_events_table.c.occurred_at)

__all__ = ["backup_runs_table", "system_events_table"]
