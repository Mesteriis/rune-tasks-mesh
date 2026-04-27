from dataclasses import dataclass
from enum import StrEnum

from apps.integrations.domain import ExternalTask
from apps.tasks.domain import ExternalLink, SyncState, Task


class SyncConflictStrategy(StrEnum):
    LAST_WRITE_WINS = "last_write_wins"
    LOCAL_PRIORITY = "local_priority"
    EXTERNAL_PRIORITY = "external_priority"


class SyncMergeAction(StrEnum):
    APPLY_EXTERNAL = "apply_external"
    KEEP_LOCAL = "keep_local"
    NOOP = "noop"


@dataclass(slots=True, frozen=True)
class SyncMergeDecision:
    action: SyncMergeAction
    sync_state: SyncState
    conflict: bool
    reason: str


class SyncMergePolicy:
    def decide(
        self,
        *,
        task: Task,
        link: ExternalLink,
        external_task: ExternalTask,
        strategy: SyncConflictStrategy,
    ) -> SyncMergeDecision:
        last_sync_at = link.last_sync_at
        external_changed = last_sync_at is None or external_task.updated_at > last_sync_at
        local_changed = last_sync_at is None or task.updated_at > last_sync_at

        if not external_changed:
            return SyncMergeDecision(
                action=SyncMergeAction.NOOP,
                sync_state=SyncState.OK,
                conflict=False,
                reason="external_not_newer_than_last_sync",
            )

        if local_changed and external_changed:
            return self._resolve_conflict(task=task, external_task=external_task, strategy=strategy)

        return SyncMergeDecision(
            action=SyncMergeAction.APPLY_EXTERNAL,
            sync_state=SyncState.OK,
            conflict=False,
            reason="external_changed_since_last_sync",
        )

    def _resolve_conflict(
        self,
        *,
        task: Task,
        external_task: ExternalTask,
        strategy: SyncConflictStrategy,
    ) -> SyncMergeDecision:
        if strategy == SyncConflictStrategy.LOCAL_PRIORITY:
            return SyncMergeDecision(
                action=SyncMergeAction.KEEP_LOCAL,
                sync_state=SyncState.CONFLICT,
                conflict=True,
                reason="local_priority_conflict",
            )

        if strategy == SyncConflictStrategy.EXTERNAL_PRIORITY:
            return SyncMergeDecision(
                action=SyncMergeAction.APPLY_EXTERNAL,
                sync_state=SyncState.OK,
                conflict=True,
                reason="external_priority_conflict",
            )

        if external_task.updated_at > task.updated_at:
            return SyncMergeDecision(
                action=SyncMergeAction.APPLY_EXTERNAL,
                sync_state=SyncState.OK,
                conflict=True,
                reason="last_write_wins_external",
            )

        return SyncMergeDecision(
            action=SyncMergeAction.KEEP_LOCAL,
            sync_state=SyncState.OK,
            conflict=True,
            reason="last_write_wins_local",
        )


__all__ = ["SyncConflictStrategy", "SyncMergeAction", "SyncMergeDecision", "SyncMergePolicy"]

