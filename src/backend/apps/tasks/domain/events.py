from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

TaskEventName = Literal["task_created", "task_updated", "task_moved", "external_update_received"]


@dataclass(slots=True, frozen=True)
class TaskEvent:
    name: TaskEventName
    task_id: UUID
    project_id: UUID
    occurred_at: datetime
    payload: dict[str, object]


__all__ = ["TaskEvent", "TaskEventName"]
