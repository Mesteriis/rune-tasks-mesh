import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from apps.integrations.domain import ExternalRef, ExternalTask
from apps.integrations.infrastructure import InMemoryIntegrationAdapterRegistry
from apps.projects.domain import ProjectGroupType
from apps.sync.application import PeriodicPullLoop, SyncCommandService
from apps.sync.contracts import NormalizedExternalTaskIn, SyncRunRead
from apps.sync.domain import SyncConflictStrategy, SyncMergeAction, SyncMergePolicy
from apps.sync.infrastructure.repositories import SyncGroupPolicy
from apps.tasks.domain import ExternalLink, ExternalProvider, SyncPolicy, SyncState, Task, TaskStatus
from tests.helpers import build_settings, run_async


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0
        self.rollback_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1

    async def rollback(self) -> None:
        self.rollback_calls += 1


class _FakeRepository:
    def __init__(
        self,
        task: Task | None,
        link: ExternalLink | None,
        *,
        group_policy: SyncGroupPolicy | None = None,
    ) -> None:
        self.task = task
        self.link = link
        self.group_policy = group_policy or SyncGroupPolicy(
            group_id=uuid4(),
            provider=ExternalProvider.GITHUB.value,
            type=ProjectGroupType.EXTERNAL,
            sync_enabled=True,
        )
        self.applied: list[ExternalTask] = []
        self.link_states: list[SyncState] = []
        self.sync_runs: list[dict[str, object]] = []
        self.events: list[dict[str, object]] = []
        self.isolated_groups: list[tuple[UUID, str]] = []

    async def get_link_by_external(self, provider: ExternalProvider, external_id: str) -> ExternalLink | None:
        if self.link is None:
            return None
        if self.link.provider == provider and self.link.external_id == external_id:
            return self.link
        return None

    async def get_task_for_link(self, link: ExternalLink) -> Task | None:
        if self.task is None or self.task.id != link.task_id:
            return None
        return self.task

    async def get_task_group_policy(self, task_id: UUID) -> SyncGroupPolicy | None:
        if self.task is None or self.task.id != task_id:
            return None
        return self.group_policy

    async def get_group_policy(self, group_id: UUID) -> SyncGroupPolicy | None:
        if self.group_policy.group_id != group_id:
            return None
        return self.group_policy

    async def list_group_providers(self, group_id: UUID) -> tuple[ExternalProvider, ...]:
        if self.group_policy.group_id != group_id or self.link is None:
            return ()
        return (self.link.provider,)

    async def list_sync_enabled_group_ids(self) -> tuple[UUID, ...]:
        return (self.group_policy.group_id,) if self.group_policy.can_sync else ()

    async def read_status_counts(self) -> dict[str, int]:
        return {
            "local_groups": 1 if self.group_policy.type == ProjectGroupType.LOCAL else 0,
            "external_groups": 1 if self.group_policy.type == ProjectGroupType.EXTERNAL else 0,
            "sync_enabled_groups": 1 if self.group_policy.can_sync else 0,
            "external_links": 1 if self.link is not None else 0,
            "conflicted_links": 1 if self.link is not None and self.link.sync_state == SyncState.CONFLICT else 0,
        }

    async def record_sync_run(
        self,
        *,
        provider: ExternalProvider,
        group_id: UUID | None,
        status: str,
        processed: int,
        conflicts: int,
        duration_ms: int,
        started_at: datetime,
        completed_at: datetime | None,
        error: str | None,
    ) -> None:
        self.sync_runs.append(
            {
                "provider": provider,
                "group_id": group_id,
                "status": status,
                "processed": processed,
                "conflicts": conflicts,
                "duration_ms": duration_ms,
                "started_at": started_at,
                "completed_at": completed_at,
                "error": error,
            }
        )

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        self.events.append({"event_type": event_type, "payload": payload})

    async def isolate_group(self, *, group_id: UUID, reason: str) -> None:
        self.isolated_groups.append((group_id, reason))
        self.group_policy = SyncGroupPolicy(
            group_id=self.group_policy.group_id,
            provider=self.group_policy.provider,
            type=self.group_policy.type,
            sync_enabled=False,
        )

    async def apply_external_task(self, *, task: Task, external_task: ExternalTask) -> Task:
        self.applied.append(external_task)
        updated = Task(
            id=task.id,
            project_id=task.project_id,
            title=external_task.title,
            description=external_task.description,
            status=external_task.status or task.status,
            column_id=task.column_id,
            created_at=task.created_at,
            updated_at=external_task.updated_at,
            sync_policy=task.sync_policy,
            entity_version=task.entity_version + 1,
        )
        self.task = updated
        return updated

    async def update_link_state(
        self,
        *,
        link: ExternalLink,
        external_task: ExternalTask,
        sync_state: SyncState,
    ) -> ExternalLink:
        self.link_states.append(sync_state)
        updated = ExternalLink(
            id=link.id,
            task_id=link.task_id,
            provider=external_task.provider,
            external_id=external_task.external_id,
            external_url=external_task.external_url,
            last_sync_at=datetime.now(UTC),
            sync_state=sync_state,
            external_snapshot=dict(external_task.snapshot),
        )
        self.link = updated
        return updated


class _FakeAdapter:
    provider = ExternalProvider.GITHUB

    def __init__(self, updates: list[ExternalTask]) -> None:
        self.updates = updates

    async def fetch_updates(self, _since: datetime) -> list[ExternalTask]:
        return self.updates

    async def create_task(self, task: Task) -> ExternalRef:
        return ExternalRef(provider=self.provider, external_id=str(task.id), external_url="", snapshot={})

    async def update_task(self, _task: Task, _link: ExternalLink) -> None:
        return None

    async def handle_webhook(self, _payload: Mapping[str, object]) -> ExternalTask | None:
        return None


class _FailingAdapter(_FakeAdapter):
    async def fetch_updates(self, _since: datetime) -> list[ExternalTask]:
        msg = "sync worker interrupted"
        raise RuntimeError(msg)


class _CapturePublisher:
    def __init__(self) -> None:
        self.results: list[object] = []

    async def publish_sync_result(self, result: object) -> None:
        self.results.append(result)

    async def publish_sync_completed(self, result: object) -> None:
        self.results.append(result)


def _task_fixture(*, updated_at: datetime) -> Task:
    return Task(
        id=uuid4(),
        project_id=uuid4(),
        title="Local title",
        description="",
        status=TaskStatus.TODO,
        column_id=uuid4(),
        created_at=updated_at - timedelta(days=1),
        updated_at=updated_at,
        sync_policy=SyncPolicy.BIDIRECTIONAL,
        entity_version=1,
    )


def _link_fixture(task: Task, *, last_sync_at: datetime | None) -> ExternalLink:
    return ExternalLink(
        id=uuid4(),
        task_id=task.id,
        provider=ExternalProvider.GITHUB,
        external_id="GH-1",
        external_url="https://github.example/issues/1",
        last_sync_at=last_sync_at,
        sync_state=SyncState.OK,
        external_snapshot={},
    )


def _external_task_fixture(*, updated_at: datetime) -> ExternalTask:
    return ExternalTask(
        provider=ExternalProvider.GITHUB,
        external_id="GH-1",
        external_url="https://github.example/issues/1",
        title="External title",
        description="Updated remotely",
        status=TaskStatus.IN_PROGRESS,
        updated_at=updated_at,
        snapshot={"source": "github"},
    )


def test_merge_policy_last_write_wins_applies_newer_external_update() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now)
    link = _link_fixture(task, last_sync_at=now - timedelta(minutes=5))
    external_task = _external_task_fixture(updated_at=now + timedelta(minutes=1))

    decision = SyncMergePolicy().decide(
        task=task,
        link=link,
        external_task=external_task,
        strategy=SyncConflictStrategy.LAST_WRITE_WINS,
    )

    assert decision.action == SyncMergeAction.APPLY_EXTERNAL
    assert decision.conflict is True
    assert decision.sync_state == SyncState.OK


def test_merge_policy_local_priority_keeps_local_and_marks_conflict() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now)
    link = _link_fixture(task, last_sync_at=now - timedelta(minutes=5))
    external_task = _external_task_fixture(updated_at=now + timedelta(minutes=1))

    decision = SyncMergePolicy().decide(
        task=task,
        link=link,
        external_task=external_task,
        strategy=SyncConflictStrategy.LOCAL_PRIORITY,
    )

    assert decision.action == SyncMergeAction.KEEP_LOCAL
    assert decision.conflict is True
    assert decision.sync_state == SyncState.CONFLICT


def test_sync_command_service_ingests_external_update_with_explicit_commit_and_event() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now - timedelta(minutes=10))
    link = _link_fixture(task, last_sync_at=now - timedelta(minutes=5))
    repository = _FakeRepository(task, link)
    publisher = _CapturePublisher()
    uow = _FakeUow()
    service = SyncCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry(),
        event_publisher=cast(Any, publisher),
        merge_policy=SyncMergePolicy(),
    )

    result = run_async(
        service.ingest_external_update(
            NormalizedExternalTaskIn(
                provider=ExternalProvider.GITHUB,
                external_id=link.external_id,
                external_url=link.external_url,
                title="External title",
                description="Updated remotely",
                status=TaskStatus.IN_PROGRESS,
                updated_at=now,
                snapshot={"source": "github"},
            )
        )
    )

    assert result.action == SyncMergeAction.APPLY_EXTERNAL
    assert repository.applied[0].title == "External title"
    assert repository.link_states == [SyncState.OK]
    assert uow.commit_calls == 1
    assert publisher.results == [result]


def test_sync_command_service_skips_local_group_external_update() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now - timedelta(minutes=10))
    link = _link_fixture(task, last_sync_at=now - timedelta(minutes=5))
    repository = _FakeRepository(
        task,
        link,
        group_policy=SyncGroupPolicy(
            group_id=uuid4(),
            provider=None,
            type=ProjectGroupType.LOCAL,
            sync_enabled=False,
        ),
    )
    publisher = _CapturePublisher()
    uow = _FakeUow()
    service = SyncCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry(),
        event_publisher=cast(Any, publisher),
        merge_policy=SyncMergePolicy(),
    )

    result = run_async(
        service.ingest_external_update(
            NormalizedExternalTaskIn(
                provider=ExternalProvider.GITHUB,
                external_id=link.external_id,
                external_url=link.external_url,
                title="External title",
                description="Updated remotely",
                status=TaskStatus.IN_PROGRESS,
                updated_at=now,
                snapshot={"source": "github"},
            )
        )
    )

    assert result.action == SyncMergeAction.NOOP
    assert result.sync_state == SyncState.OK
    assert result.reason == "local_group_skipped"
    assert repository.applied == []
    assert repository.link_states == []
    assert uow.commit_calls == 1
    assert publisher.results == [result]


def test_sync_command_service_pull_counts_missing_external_links() -> None:
    now = datetime.now(UTC)
    external_task = _external_task_fixture(updated_at=now)
    repository = _FakeRepository(task=None, link=None)
    service = SyncCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: _FakeAdapter([external_task])}),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
    )

    run = run_async(
        service.pull_provider_updates(
            provider=ExternalProvider.GITHUB,
            since=now - timedelta(hours=1),
            strategy=SyncConflictStrategy.LAST_WRITE_WINS,
        )
    )

    assert run.processed == 1
    assert run.missing_links == 1
    assert run.results[0].sync_state == SyncState.ERROR
    assert repository.events[0]["event_type"] == "sync_completed"


def test_sync_command_service_records_failed_run_when_sync_process_is_interrupted() -> None:
    now = datetime.now(UTC)
    repository = _FakeRepository(task=None, link=None)
    uow = _FakeUow()
    service = SyncCommandService(
        uow=cast(Any, uow),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: _FailingAdapter([])}),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
    )

    with pytest.raises(RuntimeError, match="interrupted"):
        run_async(
            service.pull_provider_updates(
                provider=ExternalProvider.GITHUB,
                since=now - timedelta(hours=1),
            )
        )

    assert uow.rollback_calls == 1
    assert repository.sync_runs[0]["status"] == "failed"
    assert repository.sync_runs[0]["error"] == "sync worker interrupted"


def test_sync_command_service_isolates_group_when_group_sync_fails() -> None:
    now = datetime.now(UTC)
    group_id = uuid4()
    repository = _FakeRepository(
        task=None,
        link=None,
        group_policy=SyncGroupPolicy(
            group_id=group_id,
            provider=ExternalProvider.GITHUB.value,
            type=ProjectGroupType.EXTERNAL,
            sync_enabled=True,
        ),
    )
    service = SyncCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: _FailingAdapter([])}),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
    )

    with pytest.raises(RuntimeError, match="interrupted"):
        run_async(
            service.pull_provider_updates(
                provider=ExternalProvider.GITHUB,
                since=now - timedelta(hours=1),
                group_id=group_id,
            )
        )

    assert repository.isolated_groups == [(group_id, "sync worker interrupted")]
    assert repository.events[0]["event_type"] == "integration_isolated"
    assert repository.sync_runs[0]["status"] == "failed"


def test_sync_command_service_chaos_interrupt_records_failed_run() -> None:
    now = datetime.now(UTC)
    group_id = uuid4()
    repository = _FakeRepository(task=None, link=None)
    service = SyncCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry({ExternalProvider.GITHUB: _FakeAdapter([])}),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
        settings=build_settings(system={"chaos_mode": True, "chaos_interrupt_sync": True}),
    )

    with pytest.raises(RuntimeError, match="chaos interrupt sync"):
        run_async(
            service.pull_provider_updates(
                provider=ExternalProvider.GITHUB,
                since=now - timedelta(hours=1),
                group_id=group_id,
            )
        )

    assert repository.isolated_groups == [(group_id, "chaos interrupt sync")]
    assert repository.sync_runs[0]["status"] == "failed"
    assert repository.sync_runs[0]["error"] == "chaos interrupt sync"


def test_sync_command_service_duplicate_external_update_is_idempotent() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now - timedelta(minutes=2))
    link = _link_fixture(task, last_sync_at=now)
    repository = _FakeRepository(task, link)
    service = SyncCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(Any, repository),
        adapter_registry=InMemoryIntegrationAdapterRegistry(),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
    )

    result = run_async(
        service.ingest_external_update(
            NormalizedExternalTaskIn(
                provider=ExternalProvider.GITHUB,
                external_id=link.external_id,
                external_url=link.external_url,
                title="External title",
                description="Duplicate delivery",
                status=TaskStatus.IN_PROGRESS,
                updated_at=now - timedelta(seconds=1),
                snapshot={"source": "github"},
            )
        )
    )

    assert result.action == SyncMergeAction.NOOP
    assert result.reason == "external_not_newer_than_last_sync"
    assert repository.applied == []
    assert repository.link_states == []


def test_sync_command_service_group_sync_skips_local_groups() -> None:
    now = datetime.now(UTC)
    task = _task_fixture(updated_at=now)
    group_policy = SyncGroupPolicy(group_id=uuid4(), provider=None, type=ProjectGroupType.LOCAL, sync_enabled=False)
    service = SyncCommandService(
        uow=cast(Any, _FakeUow()),
        repository=cast(
            Any, _FakeRepository(task=task, link=_link_fixture(task, last_sync_at=None), group_policy=group_policy)
        ),
        adapter_registry=InMemoryIntegrationAdapterRegistry(
            {ExternalProvider.GITHUB: _FakeAdapter([_external_task_fixture(updated_at=now)])}
        ),
        event_publisher=cast(Any, _CapturePublisher()),
        merge_policy=SyncMergePolicy(),
    )

    runs = run_async(
        service.run_group_sync(
            group_id=group_policy.group_id,
            since=now - timedelta(hours=1),
            strategy=SyncConflictStrategy.LAST_WRITE_WINS,
        )
    )

    assert runs == ()


def test_periodic_pull_loop_runs_until_stop_event_is_set() -> None:
    now = datetime.now(UTC)
    stop_event = asyncio.Event()
    calls: list[tuple[ExternalProvider, datetime, SyncConflictStrategy]] = []

    async def sync_once(
        provider: ExternalProvider,
        since: datetime,
        strategy: SyncConflictStrategy,
    ) -> SyncRunRead:
        calls.append((provider, since, strategy))
        stop_event.set()
        return SyncRunRead(
            provider=provider,
            since=since,
            strategy=strategy,
            processed=0,
            applied=0,
            kept_local=0,
            conflicts=0,
            missing_links=0,
            results=(),
        )

    loop = PeriodicPullLoop(
        provider=ExternalProvider.GITHUB,
        since=now,
        interval_seconds=60,
        strategy=SyncConflictStrategy.LAST_WRITE_WINS,
        sync_once=sync_once,
    )

    run_async(loop.run(stop_event))

    assert calls == [(ExternalProvider.GITHUB, now, SyncConflictStrategy.LAST_WRITE_WINS)]
