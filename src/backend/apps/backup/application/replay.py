from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from uuid import UUID

from apps.backup.contracts import ReplayResultRead, ReplayTaskRead
from apps.system.application.integrity import compute_state_hash, replay_events


class EventReplayError(ValueError):
    """Raised when an event stream cannot be applied deterministically."""


@dataclass(slots=True, frozen=True)
class EventReplayService:
    def replay(
        self,
        *,
        snapshot: Mapping[str, object],
        events: Iterable[Mapping[str, object]],
    ) -> ReplayResultRead:
        try:
            replayed = replay_events(snapshot, events)
        except ValueError as exc:
            raise EventReplayError(str(exc)) from exc

        tasks = tuple(
            ReplayTaskRead(
                id=UUID(str(task["id"])),
                project_id=UUID(str(task["project_id"])),
                title=str(task["title"]),
                description=str(task["description"]),
                status=str(task["status"]),
                column_id=UUID(str(task["column_id"])),
                sync_policy=str(task["sync_policy"]),
                entity_version=int(str(task["entity_version"])),
            )
            for task in sorted(replayed.state["tasks"], key=lambda row: str(row["id"]))
        )
        return ReplayResultRead(
            applied_events=replayed.applied_events,
            skipped_events=replayed.skipped_events,
            tasks_count=len(tasks),
            state_hash=compute_state_hash(replayed.state),
            tasks=tasks,
        )


__all__ = ["EventReplayError", "EventReplayService"]
