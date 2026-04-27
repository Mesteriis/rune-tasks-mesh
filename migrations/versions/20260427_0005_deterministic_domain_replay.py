"""Add deterministic domain metadata for integration groups and projects.

Revision ID: 20260427_0005
Revises: 20260427_0004
Create Date: 2026-04-27 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260427_0005"
down_revision: str | None = "20260427_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("project_groups", sa.Column("provider", sa.String(length=40), nullable=True))
    op.add_column(
        "project_groups",
        sa.Column("config", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
    )
    op.alter_column("project_groups", "config", server_default=None)
    op.execute(
        """
        UPDATE project_groups AS groups
        SET provider = providers.provider
        FROM (
            SELECT projects.group_id, MIN(external_links.provider) AS provider
            FROM projects
            JOIN tasks ON tasks.project_id = projects.id
            JOIN external_links ON external_links.task_id = tasks.id
            GROUP BY projects.group_id
        ) AS providers
        WHERE groups.id = providers.group_id
          AND groups.group_type = 'external'
          AND groups.provider IS NULL
        """
    )
    op.execute("UPDATE project_groups SET provider = 'github' WHERE group_type = 'external' AND provider IS NULL")
    op.create_check_constraint(
        op.f("ck_project_groups_project_groups_provider_supported"),
        "project_groups",
        "provider IS NULL OR provider in ('jira', 'github', 'gitlab', 'gitea', 'teamcity', 'telegram')",
    )
    op.create_check_constraint(
        op.f("ck_project_groups_project_groups_provider_matches_type"),
        "project_groups",
        "((group_type = 'local') AND provider IS NULL) OR ((group_type = 'external') AND provider IS NOT NULL)",
    )
    op.create_index("ix_project_groups_provider", "project_groups", ["provider"])

    op.add_column("projects", sa.Column("external_id", sa.String(length=300), nullable=True))
    op.add_column("projects", sa.Column("sync_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column("projects", "sync_enabled", server_default=None)
    op.create_check_constraint(
        op.f("ck_projects_projects_synced_requires_external_id"),
        "projects",
        "(sync_enabled = false) OR (external_id IS NOT NULL)",
    )
    op.create_index("ix_projects_external_id", "projects", ["external_id"])


def downgrade() -> None:
    op.drop_index("ix_projects_external_id", table_name="projects")
    op.drop_constraint(op.f("ck_projects_projects_synced_requires_external_id"), "projects", type_="check")
    op.drop_column("projects", "sync_enabled")
    op.drop_column("projects", "external_id")
    op.drop_index("ix_project_groups_provider", table_name="project_groups")
    op.drop_constraint(op.f("ck_project_groups_project_groups_provider_matches_type"), "project_groups", type_="check")
    op.drop_constraint(op.f("ck_project_groups_project_groups_provider_supported"), "project_groups", type_="check")
    op.drop_column("project_groups", "config")
    op.drop_column("project_groups", "provider")
