from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from apps.integrations.application import IntegrationCommandService, IntegrationQueryService
from apps.integrations.contracts import ExternalLinkCreate
from apps.integrations.domain import ExternalRef, ExternalTask
from apps.integrations.infrastructure import InMemoryIntegrationAdapterRegistry
from apps.integrations.infrastructure.repositories import IntegrationGroupPolicy
from apps.projects.domain import ProjectGroupType
from apps.tasks.domain import ExternalLink, ExternalProvider, SyncPolicy, SyncState, Task, TaskStatus
from core.errors import ValidationFailedError
from tests.helpers import run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeRepository:
    def __init__(
        self,
        task: Task,
        link: ExternalLink | None = None,
        *,
        group_policy: IntegrationGroupPolicy | None = None,
    ) -> None:
        self.task = task
        self.link = link
        self.group_policy = group_policy or IntegrationGroupPolicy(
            group_id=uuid4(),
            provider=ExternalProvider.GITHUB.value,
            type=ProjectGroupType.EXTERNAL,
            sync_enabled=True,
        )
        self.upserted: list[ExternalRef] = []
        self.recorded: list[ExternalTask] = []
        self.events: list[dict[str, object]] = []

    async def get_task(self, task_id: UUID) -> Task:
        assert task_id == self.task.id
        return self.task

    async def get_task_group_policy(self, task_id: UUID) -> IntegrationGroupPolicy | None:
        if task_id != self.task.id:
            return None
        return self.group_policy

    async def get_link_for_task(self, task_id: UUID, provider: ExternalProvider) -> ExternalLink:
        assert self.link is not None
        assert task_id == self.link.task_id
        assert provider == self.link.provider
        return self.link

    async def upsert_link(
        self,
        *,
        task_id: UUID,
        ref: ExternalRef,
        sync_state: SyncState = SyncState.OK,
        last_sync_at: datetime | None = None,
    ) -> ExternalLink:
        self.upserted.append(ref)
        link = ExternalLink(
            id=self.link.id if self.link else uuid4(),
            task_id=task_id,
            provider=ref.provider,
            external_id=ref.external_id,
            external_url=ref.external_url,
            last_sync_at=last_sync_at or datetime.now(UTC),
            sync_state=sync_state,
            external_snapshot=dict(ref.snapshot),
        )
        self.link = link
        return link

    async def record_external_update(
        self,
        external_task: ExternalTask,
        *,
        sync_state: SyncState = SyncState.OK,
    ) -> ExternalLink | None:
        self.recorded.append(external_task)
        if self.link is None:
            return None
        self.link = ExternalLink(
            id=self.link.id,
            task_id=self.link.task_id,
            provider=external_task.provider,
            external_id=external_task.external_id,
            external_url=external_task.external_url,
            last_sync_at=datetime.now(UTC),
            sync_state=sync_state,
            external_snapshot=dict(external_task.snapshot),
        )
        return self.link

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        self.events.append({"event_type": event_type, "payload": payload})


class _FakeAdapter:
    provider = ExternalProvider.GITHUB

    def __init__(self, external_task: ExternalTask | None = None) -> None:
        self.external_task = external_task
        self.created: list[Task] = []
        self.updated: list[tuple[Task, ExternalLink]] = []
        self.webhooks: list[Mapping[str, object]] = []

    async def fetch_updates(self, _since: datetime) -> list[ExternalTask]:
        return [self.external_task] if self.external_task is not None else []

    async def create_task(self, task: Task) -> ExternalRef:
        self.created.append(task)
        return ExternalRef(
            provider=self.provider,
            external_id="GH-1",
            external_url="https://github.example/issues/1",
            snapshot={"title": task.title},
        )

    async def update_task(self, task: Task, link: ExternalLink) -> None:
        self.updated.append((task, link))

    async def handle_webhook(self, payload: Mapping[str, object]) -> ExternalTask | None:
        self.webhooks.append(payload)
        return self.external_task


class _CapturePublisher:
    def __init__(self) -> None:
        self.events: list[tuple[ExternalTask, UUID | None]] = []

    async def publish_external_update(self, external_task: ExternalTask, *, task_id: UUID | None) -> None:
        self.events.append((external_task, task_id))


def _task_fixture() -> Task:
    now = datetime.now(UTC)
    return Task(
        id=uuid4(),
        project_id=uuid4(),
        title="Review GitHub sync policy",
        description="",
        status=TaskStatus.TODO,
        column_id=uuid4(),
        created_at=now,
        updated_at=now,
        sync_policy=SyncPolicy.BIDIRECTIONAL,
        entity_version=1,
    )


def _link_fixture(task: Task) -> ExternalLink:
    return ExternalLink(
        id=uuid4(),
        task_id=task.id,
        provider=ExternalProvider.GITHUB,
        external_id="GH-1",
        external_url="https://github.example/issues/1",
        last_sync_at=None,
        sync_state=SyncState.OK,
        external_snapshot={},
    )


def test_integration_query_service_lists_registered_providers() -> None:
    adapter = _FakeAdapter()
    service = IntegrationQueryService(
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: adapter})
    )

    providers = run_async(service.list_providers())

    assert [provider.provider for provider in providers.providers] == [ExternalProvider.GITHUB]


def test_integration_command_service_pushes_task_and_links_external_ref() -> None:
    task = _task_fixture()
    adapter = _FakeAdapter()
    repository = _FakeRepository(task)
    uow = _FakeUow()
    service = IntegrationCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: adapter}),
        event_publisher=cast(Any, _CapturePublisher()),
    )

    result = run_async(service.push_task_to_provider(task.id, ExternalProvider.GITHUB))

    assert adapter.created == [task]
    assert repository.upserted[0].external_id == "GH-1"
    assert result.link.task_id == task.id
    assert result.link.sync_state == SyncState.OK
    assert uow.commit_calls == 1


def test_integration_command_service_records_webhook_update_and_publishes_event() -> None:
    task = _task_fixture()
    link = _link_fixture(task)
    external_task = ExternalTask(
        provider=ExternalProvider.GITHUB,
        external_id=link.external_id,
        external_url=link.external_url,
        title="Review GitHub sync policy",
        description="",
        status=TaskStatus.IN_PROGRESS,
        updated_at=datetime.now(UTC),
        snapshot={"state": "open"},
    )
    publisher = _CapturePublisher()
    repository = _FakeRepository(task, link)
    uow = _FakeUow()
    service = IntegrationCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: _FakeAdapter(external_task)}),
        event_publisher=publisher,
    )

    receipt = run_async(service.handle_webhook(ExternalProvider.GITHUB, {"action": "edited"}))

    assert receipt.accepted is True
    assert receipt.task_id == task.id
    assert repository.recorded == [external_task]
    assert repository.events[0]["event_type"] == "external_update_received"
    assert publisher.events == [(external_task, task.id)]
    assert uow.commit_calls == 1


def test_integration_command_service_creates_manual_external_link() -> None:
    task = _task_fixture()
    repository = _FakeRepository(
        task,
        group_policy=IntegrationGroupPolicy(
            group_id=uuid4(),
            provider=ExternalProvider.GITLAB.value,
            type=ProjectGroupType.EXTERNAL,
            sync_enabled=True,
        ),
    )
    uow = _FakeUow()
    service = IntegrationCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITLAB: _FakeAdapter()}),
        event_publisher=cast(Any, _CapturePublisher()),
    )

    result = run_async(
        service.create_external_link(
            ExternalLinkCreate(
                task_id=task.id,
                provider=ExternalProvider.GITLAB,
                external_id="GL-7",
                external_url="https://gitlab.example/issues/7",
                external_snapshot={"state": "opened"},
            )
        )
    )

    assert result.link.provider == ExternalProvider.GITLAB
    assert result.link.external_snapshot == {"state": "opened"}
    assert uow.commit_calls == 1


def test_integration_command_service_rejects_external_link_for_local_group() -> None:
    task = _task_fixture()
    repository = _FakeRepository(
        task,
        group_policy=IntegrationGroupPolicy(
            group_id=uuid4(),
            provider=None,
            type=ProjectGroupType.LOCAL,
            sync_enabled=False,
        ),
    )
    service = IntegrationCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry(),
        event_publisher=cast(Any, _CapturePublisher()),
    )

    with pytest.raises(ValidationFailedError):
        run_async(
            service.create_external_link(
                ExternalLinkCreate(
                    task_id=task.id,
                    provider=ExternalProvider.GITHUB,
                    external_id="GH-1",
                    external_url="https://github.example/issues/1",
                )
            )
        )


def test_integration_command_service_rejects_provider_mismatch_for_external_group() -> None:
    task = _task_fixture()
    repository = _FakeRepository(task)
    service = IntegrationCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITLAB: _FakeAdapter()}),
        event_publisher=cast(Any, _CapturePublisher()),
    )

    with pytest.raises(ValidationFailedError):
        run_async(
            service.create_external_link(
                ExternalLinkCreate(
                    task_id=task.id,
                    provider=ExternalProvider.GITLAB,
                    external_id="GL-1",
                    external_url="https://gitlab.example/issues/1",
                )
            )
        )
