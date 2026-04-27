from core.db import Base
from sqlalchemy import JSON, CheckConstraint, Column, DateTime, Index, Integer, String, Table, Text
from sqlalchemy import Uuid as SqlUuid

queue_jobs_table = Table(
    "queue_jobs",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("queue_name", String(length=200), nullable=False),
    Column("job_type", String(length=120), nullable=False),
    Column("status", String(length=40), nullable=False),
    Column("attempts", Integer(), nullable=False),
    Column("max_attempts", Integer(), nullable=False),
    Column("payload", JSON(), nullable=False),
    Column("last_error", Text(), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("next_retry_at", DateTime(timezone=True), nullable=True),
    Column("completed_at", DateTime(timezone=True), nullable=True),
    CheckConstraint(
        "status IN ('queued', 'running', 'completed', 'failed', 'dead_letter')",
        name="queue_jobs_status_supported",
    ),
)

Index("ix_queue_jobs_status", queue_jobs_table.c.status)
Index("ix_queue_jobs_queue_status", queue_jobs_table.c.queue_name, queue_jobs_table.c.status)
Index("ix_queue_jobs_job_type", queue_jobs_table.c.job_type)

__all__ = ["queue_jobs_table"]
