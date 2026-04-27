"""Add system integrity metadata and corrupted backup status.

Revision ID: 20260427_0006
Revises: 20260427_0005
Create Date: 2026-04-27 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260427_0006"
down_revision: str | None = "20260427_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("backup_runs", sa.Column("state_hash", sa.String(length=64), nullable=True))
    op.drop_constraint(op.f("ck_backup_runs_backup_runs_status_supported"), "backup_runs", type_="check")
    op.create_check_constraint(
        op.f("ck_backup_runs_backup_runs_status_supported"),
        "backup_runs",
        "status IN ('running', 'completed', 'failed', 'corrupted')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_backup_runs_backup_runs_status_supported"), "backup_runs", type_="check")
    op.create_check_constraint(
        op.f("ck_backup_runs_backup_runs_status_supported"),
        "backup_runs",
        "status IN ('running', 'completed', 'failed')",
    )
    op.drop_column("backup_runs", "state_hash")
