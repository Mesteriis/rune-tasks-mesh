from typing import Any, cast

from apps.system.application.diagnostics import SystemDiagnosticsService
from tests.helpers import build_settings, run_async

GROUP_ID = "00000000-0000-4000-8000-000000000001"
PROJECT_ID = "00000000-0000-4000-8000-000000000002"
COLUMN_ID = "00000000-0000-4000-8000-000000000003"
TASK_ID = "00000000-0000-4000-8000-000000000004"


class _FakeUow:
    def __init__(self) -> None:
        self.commit_calls = 0

    async def commit(self) -> None:
        self.commit_calls += 1


class _FakeDiagnosticsPort:
    def __init__(
        self,
        *,
        state: dict[str, object],
        sync_depth: int = 0,
        backup_depth: int = 0,
        dead_letters: int = 0,
        stuck_jobs: int = 0,
        latest_backup_status: str | None = None,
    ) -> None:
        self.state = state
        self.sync_depth = sync_depth
        self.backup_depth = backup_depth
        self.dead_letters = dead_letters
        self.stuck_jobs = stuck_jobs
        self.latest_backup_status_value = latest_backup_status
        self.events: list[dict[str, object]] = []

    async def current_state_snapshot(self) -> dict[str, object]:
        return self.state

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        self.events.append({"event_type": event_type, "payload": payload})

    async def queue_depth(self, queue_name: str) -> int:
        if "sync" in queue_name:
            return self.sync_depth
        return self.backup_depth

    async def dead_letter_jobs_count(self) -> int:
        return self.dead_letters

    async def stuck_jobs_count(self, *, older_than_seconds: int) -> int:
        return self.stuck_jobs

    async def latest_backup_status(self) -> str | None:
        return self.latest_backup_status_value


def test_diagnostics_emit_invariant_queue_and_backup_corruption_events() -> None:
    state = _state()
    cast(list[dict[str, object]], state["tasks"])[0]["project_id"] = "missing-project"
    port = _FakeDiagnosticsPort(
        state=state,
        sync_depth=3,
        latest_backup_status="corrupted",
    )
    uow = _FakeUow()
    service = SystemDiagnosticsService(
        settings=build_settings(system={"max_queue_depth": 1}),
        uow=cast(Any, uow),
        port=port,
    )

    result = run_async(service.run_self_diagnostics())

    assert result.invariant_violations > 0
    assert result.queue_health == "degraded"
    assert [event["event_type"] for event in port.events] == [
        "invariant_violation",
        "queue_overflow",
        "backup_corruption",
    ]
    assert uow.commit_calls == 1


def test_diagnostics_emit_drift_detected_when_event_replay_fails() -> None:
    state = _state()
    state["events"] = [
        {
            "id": "event-1",
            "event_type": "task_created",
            "payload": {"task_id": TASK_ID},
            "occurred_at": "2026-04-27T10:00:00+00:00",
            "entity_version": 5,
        }
    ]
    port = _FakeDiagnosticsPort(state=state)
    service = SystemDiagnosticsService(
        settings=build_settings(),
        uow=cast(Any, _FakeUow()),
        port=port,
    )

    result = run_async(service.run_self_diagnostics())

    assert result.drift_status == "drift_detected"
    assert [event["event_type"] for event in port.events] == [
        "invariant_check_completed",
        "drift_detected",
    ]
    error_payload = cast(dict[str, object], port.events[1]["payload"])
    assert "project_id" in str(error_payload["error"])


def _state() -> dict[str, Any]:
    return {
        "groups": [
            {
                "id": GROUP_ID,
                "name": "Local",
                "provider": None,
                "group_type": "local",
                "sync_enabled": False,
                "config": {},
                "entity_version": 1,
            }
        ],
        "projects": [
            {
                "id": PROJECT_ID,
                "group_id": GROUP_ID,
                "name": "Runtime",
                "external_id": None,
                "sync_enabled": False,
                "entity_version": 2,
            }
        ],
        "columns": [
            {
                "id": COLUMN_ID,
                "project_id": PROJECT_ID,
                "name": "Inbox",
                "column_order": 0,
                "entity_version": 3,
            }
        ],
        "tasks": [
            {
                "id": TASK_ID,
                "project_id": PROJECT_ID,
                "title": "Stabilize backup",
                "description": "",
                "status": "todo",
                "column_id": COLUMN_ID,
                "sync_policy": "manual",
                "entity_version": 4,
            }
        ],
        "relations": [],
        "events": [],
    }
