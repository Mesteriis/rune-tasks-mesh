from uuid import uuid4

import pytest
from apps.backup.application import EventReplayError, EventReplayService


def test_event_replay_applies_task_events_in_deterministic_order() -> None:
    project_id = uuid4()
    column_id = uuid4()
    task_id = uuid4()
    snapshot = {
        "projects": [{"id": str(project_id)}],
        "columns": [{"id": str(column_id)}],
        "tasks": [],
    }
    events = [
        {
            "id": str(uuid4()),
            "event_type": "task_updated",
            "occurred_at": "2026-04-27T10:00:02+00:00",
            "entity_version": 12,
            "payload": _task_payload(
                task_id=task_id,
                project_id=project_id,
                column_id=column_id,
                title="Updated",
                entity_version=11,
            ),
        },
        {
            "id": str(uuid4()),
            "event_type": "task_created",
            "occurred_at": "2026-04-27T10:00:01+00:00",
            "entity_version": 10,
            "payload": _task_payload(
                task_id=task_id,
                project_id=project_id,
                column_id=column_id,
                title="Created",
                entity_version=10,
            ),
        },
    ]

    first = EventReplayService().replay(snapshot=snapshot, events=events)
    second = EventReplayService().replay(snapshot=snapshot, events=reversed(events))

    assert first.applied_events == 2
    assert first.tasks[0].title == "Updated"
    assert first.state_hash == second.state_hash


def test_event_replay_rejects_orphan_task_events() -> None:
    column_id = uuid4()
    snapshot = {
        "projects": [],
        "columns": [{"id": str(column_id)}],
        "tasks": [],
    }

    with pytest.raises(EventReplayError, match="missing project"):
        EventReplayService().replay(
            snapshot=snapshot,
            events=[
                {
                    "event_type": "task_created",
                    "payload": _task_payload(
                        task_id=uuid4(),
                        project_id=uuid4(),
                        column_id=column_id,
                        title="Orphan",
                        entity_version=1,
                    ),
                }
            ],
        )


def _task_payload(
    *,
    task_id: object,
    project_id: object,
    column_id: object,
    title: str,
    entity_version: int,
) -> dict[str, object]:
    return {
        "task_id": str(task_id),
        "project_id": str(project_id),
        "title": title,
        "description": "",
        "status": "todo",
        "column_id": str(column_id),
        "created_at": "2026-04-27T10:00:00+00:00",
        "updated_at": "2026-04-27T10:00:00+00:00",
        "sync_policy": "manual",
        "entity_version": entity_version,
    }
