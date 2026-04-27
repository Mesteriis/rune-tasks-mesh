import asyncio
from dataclasses import dataclass
from typing import Literal

from core.observability import get_logger
from core.settings import Settings
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from apps.system.application.integrity import compute_state_hash
from apps.system.contracts.health import (
    DeadLetterJobsRead,
    DependencyProbe,
    LivenessProbe,
    ReadinessProbe,
    SystemComponentStatus,
    SystemHealthRead,
    SystemMetricsRead,
    SystemStatusRead,
)
from apps.system.domain.ports import SystemHealthPort
from apps.tasks.domain import ExternalProvider

SYSTEM_HEALTH_LOGGER = get_logger("apps.system.application.services")


@dataclass(slots=True, frozen=True)
class SystemStatusService:
    settings: Settings
    health_port: SystemHealthPort

    async def get_liveness(self) -> LivenessProbe:
        return LivenessProbe(status="ok", service=self.settings.app.name)

    async def get_readiness(self) -> ReadinessProbe:
        checks = list(
            await asyncio.gather(
                self._probe_database(),
                self._probe_redis(),
            )
        )
        status: Literal["ok", "error"] = "ok" if all(check.status == "ok" for check in checks) else "error"

        return ReadinessProbe(status=status, service=self.settings.app.name, checks=tuple(checks))

    async def get_system_status(self) -> SystemStatusRead:
        backup_timestamps = await self.health_port.latest_backup_timestamps()
        sync_depth = await self._safe_queue_depth(self.settings.broker.taskiq_sync_queue_name)
        backup_depth = await self._safe_queue_depth(self.settings.broker.taskiq_backup_queue_name)
        failed_jobs = await self.health_port.failed_jobs_count()
        queue_health = await self._queue_health(sync_depth=sync_depth, backup_depth=backup_depth)
        state_hash = await self._safe_state_hash()
        return SystemStatusRead(
            last_backup_at=backup_timestamps["last_backup_at"],
            last_sync_at=await self.health_port.latest_sync_at(),
            last_successful_backup_at=backup_timestamps["last_successful_backup_at"],
            last_failed_backup_at=backup_timestamps["last_failed_backup_at"],
            failed_jobs_count=failed_jobs,
            queue_depth_sync=sync_depth,
            queue_depth_backup=backup_depth,
            state_hash=state_hash,
            last_invariant_check_at=await self.health_port.latest_invariant_check_at(),
            drift_status=_drift_status(await self.health_port.latest_drift_status()),
            queue_health=queue_health,
            system_mode=self._system_mode(queue_health=queue_health, failed_jobs=failed_jobs),
        )

    async def get_system_health(self) -> SystemHealthRead:
        readiness = await self.get_readiness()
        if readiness.status != "ok":
            return SystemHealthRead(
                status=readiness.status,
                service=readiness.service,
                checks=readiness.checks,
                backup="failed",
                sync="failed",
                adapters={provider.value: "failed" for provider in ExternalProvider},
            )
        backup_status = await self.health_port.latest_backup_status()
        sync_status = await self.health_port.latest_sync_status()
        adapter_statuses = await self.health_port.adapter_statuses()
        return SystemHealthRead(
            status=readiness.status,
            service=readiness.service,
            checks=readiness.checks,
            backup=_component_health(backup_status, empty_status="degraded"),
            sync=_component_health(sync_status, empty_status="ok"),
            adapters={
                provider.value: _component_health(adapter_statuses.get(provider.value), empty_status="ok")
                for provider in ExternalProvider
            },
        )

    async def get_system_metrics(self) -> SystemMetricsRead:
        return SystemMetricsRead(
            sync_duration=await self.health_port.latest_sync_duration_ms(),
            backup_duration=await self.health_port.latest_backup_duration_ms(),
            tasks_count=await self.health_port.tasks_count(),
            events_count=await self.health_port.events_count(),
        )

    async def list_dead_letter_jobs(self) -> DeadLetterJobsRead:
        return DeadLetterJobsRead(jobs=await self.health_port.list_dead_letter_jobs())

    async def _probe_database(self) -> DependencyProbe:
        try:
            await asyncio.wait_for(
                self.health_port.ping_database(),
                timeout=self.settings.system.health_timeout_seconds,
            )
        except TimeoutError:
            SYSTEM_HEALTH_LOGGER.warning(
                "System dependency probe timed out",
                dependency="postgres",
                timeout_seconds=self.settings.system.health_timeout_seconds,
                exc_info=True,
            )
            return DependencyProbe(name="postgres", status="error", detail="timeout")
        except (OSError, SQLAlchemyError):
            SYSTEM_HEALTH_LOGGER.warning(
                "System dependency probe failed",
                dependency="postgres",
                timeout_seconds=self.settings.system.health_timeout_seconds,
                exc_info=True,
            )
            return DependencyProbe(name="postgres", status="error", detail="database unavailable")

        return DependencyProbe(name="postgres", status="ok")

    async def _probe_redis(self) -> DependencyProbe:
        try:
            await asyncio.wait_for(
                self.health_port.ping_redis(),
                timeout=self.settings.system.health_timeout_seconds,
            )
        except TimeoutError:
            SYSTEM_HEALTH_LOGGER.warning(
                "System dependency probe timed out",
                dependency="redis",
                timeout_seconds=self.settings.system.health_timeout_seconds,
                exc_info=True,
            )
            return DependencyProbe(name="redis", status="error", detail="timeout")
        except (OSError, RedisError):
            SYSTEM_HEALTH_LOGGER.warning(
                "System dependency probe failed",
                dependency="redis",
                timeout_seconds=self.settings.system.health_timeout_seconds,
                exc_info=True,
            )
            return DependencyProbe(name="redis", status="error", detail="redis unavailable")

        return DependencyProbe(name="redis", status="ok")

    async def _safe_queue_depth(self, queue_name: str) -> int:
        try:
            return await self.health_port.queue_depth(queue_name)
        except RedisError:
            SYSTEM_HEALTH_LOGGER.warning("Queue depth probe failed", queue=queue_name, exc_info=True)
            return 0

    async def _safe_state_hash(self) -> str | None:
        try:
            return compute_state_hash(await self.health_port.current_state_snapshot())
        except Exception:
            SYSTEM_HEALTH_LOGGER.warning("State hash computation failed", exc_info=True)
            return None

    async def _queue_health(self, *, sync_depth: int, backup_depth: int) -> SystemComponentStatus:
        dead_letters = await self.health_port.dead_letter_jobs_count()
        stuck_jobs = await self.health_port.stuck_jobs_count(older_than_seconds=self.settings.system.stuck_job_seconds)
        max_depth = max(sync_depth, backup_depth)
        if stuck_jobs > 0 or dead_letters > self.settings.system.dlq_alert_threshold:
            return "failed"
        if dead_letters > 0 or max_depth > self.settings.system.max_queue_depth:
            return "degraded"
        return "ok"

    def _system_mode(
        self, *, queue_health: SystemComponentStatus, failed_jobs: int
    ) -> Literal["normal", "degraded", "recovery", "restore"]:
        configured_mode = self.settings.system.mode
        if configured_mode != "normal":
            return configured_mode
        if queue_health != "ok" or failed_jobs > 0:
            return "degraded"
        return "normal"


def _component_health(status: str | None, *, empty_status: SystemComponentStatus) -> SystemComponentStatus:
    if status is None:
        return empty_status
    if status == "completed":
        return "ok"
    if status in {"failed", "corrupted"}:
        return "failed"
    return "degraded"


def _drift_status(status: str | None) -> Literal["ok", "drift_detected", "unknown"]:
    if status == "drift_detected":
        return "drift_detected"
    if status == "ok":
        return "ok"
    return "unknown"
