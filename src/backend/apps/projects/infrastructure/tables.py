from core.db import Base
from sqlalchemy import JSON, Boolean, CheckConstraint, Column, ForeignKey, Index, Integer, String, Table
from sqlalchemy import Uuid as SqlUuid

project_groups_table = Table(
    "project_groups",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("name", String(length=200), nullable=False, unique=True),
    Column("provider", String(length=40), nullable=True),
    Column("group_type", String(length=20), nullable=False, default="local"),
    Column("sync_enabled", Boolean(), nullable=False, default=False),
    Column("config", JSON(), nullable=False, default=dict),
    Column("entity_version", Integer(), nullable=False, default=1),
    CheckConstraint("group_type IN ('external', 'local')", name="project_groups_type_supported"),
    CheckConstraint(
        "(group_type = 'external') OR (sync_enabled = false)",
        name="project_groups_local_sync_disabled",
    ),
    CheckConstraint(
        "provider IS NULL OR provider in ('jira', 'github', 'gitlab', 'gitea', 'teamcity', 'telegram')",
        name="project_groups_provider_supported",
    ),
    CheckConstraint(
        "((group_type = 'local') AND provider IS NULL) OR ((group_type = 'external') AND provider IS NOT NULL)",
        name="project_groups_provider_matches_type",
    ),
)
Index("ix_project_groups_provider", project_groups_table.c.provider)

projects_table = Table(
    "projects",
    Base.metadata,
    Column("id", SqlUuid(as_uuid=True), primary_key=True),
    Column("group_id", SqlUuid(as_uuid=True), ForeignKey("project_groups.id", ondelete="CASCADE"), nullable=False),
    Column("name", String(length=200), nullable=False),
    Column("external_id", String(length=300), nullable=True),
    Column("sync_enabled", Boolean(), nullable=False, default=False),
    Column("entity_version", Integer(), nullable=False, default=1),
    CheckConstraint("(sync_enabled = false) OR (external_id IS NOT NULL)", name="projects_synced_requires_external_id"),
)
Index("ix_projects_external_id", projects_table.c.external_id)
Index("ix_projects_group_id", projects_table.c.group_id)

__all__ = ["project_groups_table", "projects_table"]
