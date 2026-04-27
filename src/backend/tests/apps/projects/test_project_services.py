from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from apps.projects.application.services import ProjectCommandService
from apps.projects.contracts import ProjectCreate, ProjectGroupCreate, ProjectGroupType
from apps.projects.domain import Project, ProjectGroup
from pydantic import ValidationError
from tests.helpers import run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeProjectRepository:
    def __init__(self, group_id: UUID, project_id: UUID) -> None:
        self.group_id = group_id
        self.project_id = project_id

    async def create_group(self, command: ProjectGroupCreate) -> ProjectGroup:
        return ProjectGroup(
            id=self.group_id,
            name=command.name,
            provider=command.provider,
            type=command.type,
            sync_enabled=command.sync_enabled,
            config=dict(command.config),
        )

    async def create_project(self, command: ProjectCreate) -> Project:
        return Project(
            id=self.project_id,
            group_id=command.group_id,
            name=command.name,
            external_id=command.external_id,
            sync_enabled=command.sync_enabled,
        )


def test_project_command_service_creates_group_with_explicit_commit() -> None:
    uow = _FakeUow()
    group_id = uuid4()
    service = ProjectCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, _FakeProjectRepository(group_id=group_id, project_id=uuid4())),
    )

    created = run_async(service.create_group(ProjectGroupCreate(name="Control Plane")))

    assert created.id == group_id
    assert created.name == "Control Plane"
    assert created.provider is None
    assert created.type == ProjectGroupType.LOCAL
    assert created.sync_enabled is False
    assert created.config == {}
    assert uow.commit_calls == 1


def test_project_command_service_creates_project_with_explicit_commit() -> None:
    uow = _FakeUow()
    group_id = uuid4()
    project_id = uuid4()
    service = ProjectCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, _FakeProjectRepository(group_id=group_id, project_id=project_id)),
    )

    created = run_async(service.create_project(ProjectCreate(group_id=group_id, name="Mesh Runtime")))

    assert created.id == project_id
    assert created.group_id == group_id
    assert created.name == "Mesh Runtime"
    assert created.external_id is None
    assert created.sync_enabled is False
    assert uow.commit_calls == 1


def test_project_group_create_rejects_local_group_with_sync_enabled() -> None:
    with pytest.raises(ValidationError):
        ProjectGroupCreate(name="Offline Mesh", type=ProjectGroupType.LOCAL, sync_enabled=True)


def test_project_group_create_requires_provider_for_external_groups() -> None:
    with pytest.raises(ValidationError):
        ProjectGroupCreate(name="GitHub Mesh", type=ProjectGroupType.EXTERNAL, sync_enabled=True)


def test_project_create_requires_external_id_for_synced_projects() -> None:
    with pytest.raises(ValidationError):
        ProjectCreate(group_id=uuid4(), name="Runtime", sync_enabled=True)
