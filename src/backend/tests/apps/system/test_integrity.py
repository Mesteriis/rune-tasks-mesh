from typing import cast
from uuid import uuid4

from apps.system.application.integrity import compute_state_hash, drift_check, validate_invariants

GROUP_ID = "00000000-0000-4000-8000-000000000001"
PROJECT_ID = "00000000-0000-4000-8000-000000000002"
COLUMN_ID = "00000000-0000-4000-8000-000000000003"
TASK_ID = "00000000-0000-4000-8000-000000000004"


def test_validate_invariants_detects_orphans_duplicates_and_version_ahead() -> None:
    state = _state()
    state["metadata"] = {"snapshot_version": 5}
    cast(list[dict[str, object]], state["groups"])[0]["sync_enabled"] = True
    cast(list[dict[str, object]], state["tasks"])[0]["project_id"] = "missing-project"
    state["relations"] = [
        {
            "id": "00000000-0000-4000-8000-000000000005",
            "task_id": TASK_ID,
            "provider": "github",
            "external_id": "GH-1",
            "entity_version": 6,
        },
        {
            "id": "00000000-0000-4000-8000-000000000006",
            "task_id": "00000000-0000-4000-8000-000000000007",
            "provider": "github",
            "external_id": "GH-1",
            "entity_version": 4,
        },
    ]

    report = validate_invariants(state)

    codes = {violation.code for violation in report.violations}
    assert "local_group_has_external_sync" in codes
    assert "orphan_task" in codes
    assert "orphan_external_link" in codes
    assert "duplicate_external_id" in codes
    assert "entity_version_ahead_of_snapshot" in codes


def test_compute_state_hash_is_stable_and_excludes_timestamps() -> None:
    first = _state()
    second = _state()
    cast(list[dict[str, object]], second["tasks"])[0]["updated_at"] = "2026-04-27T11:00:00+00:00"

    assert compute_state_hash(first) == compute_state_hash(second)

    cast(list[dict[str, object]], second["tasks"])[0]["title"] = "Different title"

    assert compute_state_hash(first) != compute_state_hash(second)


def test_drift_check_replays_task_events_to_matching_state_hash() -> None:
    state = _state()
    state["events"] = [_task_event(state, title="Stabilize backup")]

    result = drift_check(state)

    assert result.matched is True
    assert result.applied_events == 1
    assert result.skipped_events == 0


def test_drift_check_detects_replay_state_mismatch() -> None:
    state = _state()
    cast(list[dict[str, object]], state["tasks"])[0]["title"] = "Current title"
    state["events"] = [_task_event(state, title="Historical title")]

    result = drift_check(state)

    assert result.matched is False
    assert result.snapshot_hash != result.replay_hash


def _state() -> dict[str, object]:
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
                "created_at": "2026-04-27T10:00:00+00:00",
                "updated_at": "2026-04-27T10:00:00+00:00",
                "sync_policy": "manual",
                "entity_version": 4,
            }
        ],
        "relations": [],
        "events": [],
    }


def _task_event(state: dict[str, object], *, title: str) -> dict[str, object]:
    task = cast(list[dict[str, object]], state["tasks"])[0]
    return {
        "id": str(uuid4()),
        "event_type": "task_created",
        "payload": {
            "task_id": task["id"],
            "project_id": task["project_id"],
            "title": title,
            "description": task["description"],
            "status": task["status"],
            "column_id": task["column_id"],
            "sync_policy": task["sync_policy"],
            "entity_version": task["entity_version"],
        },
        "occurred_at": "2026-04-27T10:00:00+00:00",
        "entity_version": task["entity_version"],
    }
