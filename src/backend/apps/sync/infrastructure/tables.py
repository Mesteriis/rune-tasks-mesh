from core.db import Base
from sqlalchemy import Column, DateTime, Index, Integer, String, Table, Text
from sqlalchemy import Uuid as SqlUuid

sync_runs_table = Table(
    "sync_runs",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("provider", String(length=40), nullable=False),
    Column("group_id", SqlUuid(as_uuid=True), nullable=True),
    Column("status", String(length=20), nullable=False),
    Column("processed", Integer(), nullable=False),
    Column("conflicts", Integer(), nullable=False),
    Column("duration_ms", Integer(), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("completed_at", DateTime(timezone=True), nullable=True),
    Column("error", Text(), nullable=True),
)

Index("ix_sync_runs_completed_at", sync_runs_table.c.completed_at)
Index("ix_sync_runs_status", sync_runs_table.c.status)
Index("ix_sync_runs_provider", sync_runs_table.c.provider)

__all__ = ["sync_runs_table"]
