from dataclasses import asdict, dataclass
from typing import Protocol

from core.db import BaseAsyncUnitOfWork
from core.settings import Settings

from apps.system.application.integrity import drift_check, validate_invariants
from apps.system.contracts import SystemComponentStatus


class SystemDiagnosticsPort(Protocol):
    async def current_state_snapshot(self) -> dict[str, object]: ...

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None: ...

    async def queue_depth(self, queue_name: str) -> int: ...

    async def dead_letter_jobs_count(self) -> int: ...

    async def stuck_jobs_count(self, *, older_than_seconds: int) -> int: ...

    async def latest_backup_status(self) -> str | None: ...


@dataclass(slots=True, frozen=True)
class SystemDiagnosticsResult:
    state_hash: str
    invariant_violations: int
    drift_status: str
    queue_health: SystemComponentStatus


@dataclass(slots=True)
class SystemDiagnosticsService:
    settings: Settings
    uow: BaseAsyncUnitOfWork
    port: SystemDiagnosticsPort

    async def run_self_diagnostics(self) -> SystemDiagnosticsResult:
        state = await self.port.current_state_snapshot()
        invariant_report = validate_invariants(state)
        if invariant_report.ok:
            await self.port.record_event(
                event_type="invariant_check_completed",
                payload={"state_hash": invariant_report.state_hash, "violations": 0},
            )
        else:
            await self.port.record_event(
                event_type="invariant_violation",
                payload={
                    "state_hash": invariant_report.state_hash,
                    "violations": [asdict(violation) for violation in invariant_report.violations],
                },
            )

        drift_status = "unknown"
        if _has_task_events(state):
            try:
                drift = drift_check(state)
            except Exception as exc:
                drift_status = "drift_detected"
                await self.port.record_event(
                    event_type="drift_detected",
                    payload={"error": str(exc), "state_hash": invariant_report.state_hash},
                )
            else:
                drift_status = "ok" if drift.matched else "drift_detected"
                await self.port.record_event(
                    event_type="drift_check_completed" if drift.matched else "drift_detected",
                    payload={
                        "snapshot_hash": drift.snapshot_hash,
                        "replay_hash": drift.replay_hash,
                        "applied_events": drift.applied_events,
                        "skipped_events": drift.skipped_events,
                    },
                )

        queue_health = await self._queue_health()
        if queue_health != "ok":
            await self.port.record_event(
                event_type="queue_overflow",
                payload={"queue_health": queue_health},
            )

        if await self.port.latest_backup_status() == "corrupted":
            await self.port.record_event(event_type="backup_corruption", payload={"status": "corrupted"})

        await self.uow.commit()
        return SystemDiagnosticsResult(
            state_hash=invariant_report.state_hash,
            invariant_violations=len(invariant_report.violations),
            drift_status=drift_status,
            queue_health=queue_health,
        )

    async def _queue_health(self) -> SystemComponentStatus:
        sync_depth = await self.port.queue_depth(self.settings.broker.taskiq_sync_queue_name)
        backup_depth = await self.port.queue_depth(self.settings.broker.taskiq_backup_queue_name)
        dead_letters = await self.port.dead_letter_jobs_count()
        stuck_jobs = await self.port.stuck_jobs_count(older_than_seconds=self.settings.system.stuck_job_seconds)
        if stuck_jobs > 0 or dead_letters > self.settings.system.dlq_alert_threshold:
            return "failed"
        if dead_letters > 0 or max(sync_depth, backup_depth) > self.settings.system.max_queue_depth:
            return "degraded"
        return "ok"


def _has_task_events(state: dict[str, object]) -> bool:
    events = state.get("events", [])
    if not isinstance(events, list):
        return False
    return any(
        event.get("event_type") in {"task_created", "task_updated", "task_moved"}
        for event in events
        if isinstance(event, dict)
    )


__all__ = ["SystemDiagnosticsResult", "SystemDiagnosticsService"]
