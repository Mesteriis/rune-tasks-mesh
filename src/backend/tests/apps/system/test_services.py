import asyncio
import time
from datetime import datetime
from typing import Any

import pytest
from apps.system.application import services as system_services_module
from apps.system.application.services import SystemStatusService
from redis.exceptions import RedisError
from tests.helpers import build_settings, run_async


class _HealthyPort:
    async def ping_database(self) -> None:
        return None

    async def ping_redis(self) -> None:
        return None

    async def queue_depth(self, queue_name: str) -> int:
        return 0

    async def latest_backup_timestamps(self) -> dict[str, datetime | None]:
        return {
            "last_backup_at": None,
            "last_successful_backup_at": None,
            "last_failed_backup_at": None,
        }

    async def latest_sync_at(self) -> datetime | None:
        return None

    async def failed_jobs_count(self) -> int:
        return 0

    async def latest_backup_duration_ms(self) -> int | None:
        return None

    async def latest_sync_duration_ms(self) -> int | None:
        return None

    async def tasks_count(self) -> int:
        return 0

    async def events_count(self) -> int:
        return 0

    async def latest_backup_status(self) -> str | None:
        return None

    async def latest_sync_status(self) -> str | None:
        return None

    async def adapter_statuses(self) -> dict[str, str]:
        return {}

    async def list_dead_letter_jobs(self, *, limit: int = 100) -> tuple[Any, ...]:
        return ()

    async def current_state_snapshot(self) -> dict[str, object]:
        return {"groups": [], "projects": [], "columns": [], "tasks": [], "relations": [], "events": []}

    async def latest_invariant_check_at(self) -> datetime | None:
        return None

    async def latest_drift_status(self) -> str | None:
        return None

    async def dead_letter_jobs_count(self) -> int:
        return 0

    async def stuck_jobs_count(self, *, older_than_seconds: int) -> int:
        return 0

    async def record_event(self, *, event_type: str, payload: dict[str, object]) -> None:
        return None


class _TimeoutDatabasePort(_HealthyPort):
    async def ping_database(self) -> None:
        await asyncio.sleep(0.05)


class _FailingRedisPort(_HealthyPort):
    async def ping_redis(self) -> None:
        raise RedisError("redis unavailable")


class _TimeoutBothPort(_HealthyPort):
    async def ping_database(self) -> None:
        await asyncio.sleep(0.3)

    async def ping_redis(self) -> None:
        await asyncio.sleep(0.3)


class _DegradedStatusPort(_HealthyPort):
    async def queue_depth(self, queue_name: str) -> int:
        return 5 if "sync" in queue_name else 0

    async def latest_backup_status(self) -> str:
        return "completed"

    async def latest_sync_status(self) -> str:
        return "completed"

    async def latest_drift_status(self) -> str:
        return "drift_detected"

    async def latest_invariant_check_at(self) -> datetime:
        return datetime(2026, 4, 27, 10, 0, 0)


class _FailedQueuePort(_HealthyPort):
    async def dead_letter_jobs_count(self) -> int:
        return 2

    async def stuck_jobs_count(self, *, older_than_seconds: int) -> int:
        return 1


class _ComponentStatusPort(_HealthyPort):
    async def latest_backup_status(self) -> str:
        return "corrupted"

    async def latest_sync_status(self) -> str:
        return "running"

    async def adapter_statuses(self) -> dict[str, str]:
        return {"github": "failed", "jira": "completed"}


class _BrokenSnapshotPort(_HealthyPort):
    async def current_state_snapshot(self) -> dict[str, object]:
        msg = "snapshot unavailable"
        raise RuntimeError(msg)


class _CaptureLogger:
    def __init__(self, calls: list[tuple[str, dict[str, Any]]]) -> None:
        self._calls = calls

    def warning(self, event: str, **context: Any) -> None:
        self._calls.append((event, context))


def test_readiness_returns_timeout_probe_and_logs_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    service = SystemStatusService(
        settings=build_settings(system={"health_timeout_seconds": 0.01}),
        health_port=_TimeoutDatabasePort(),
    )

    monkeypatch.setattr(system_services_module, "SYSTEM_HEALTH_LOGGER", _CaptureLogger(calls))

    readiness = run_async(service.get_readiness())

    assert readiness.status == "error"
    assert readiness.checks[0].model_dump() == {"name": "postgres", "status": "error", "detail": "timeout"}
    assert readiness.checks[1].model_dump() == {"name": "redis", "status": "ok", "detail": None}
    assert calls == [
        (
            "System dependency probe timed out",
            {
                "dependency": "postgres",
                "timeout_seconds": 0.01,
                "exc_info": True,
            },
        )
    ]


def test_readiness_logs_failures_but_keeps_safe_api_details(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    service = SystemStatusService(
        settings=build_settings(system={"health_timeout_seconds": 0.5}),
        health_port=_FailingRedisPort(),
    )

    monkeypatch.setattr(system_services_module, "SYSTEM_HEALTH_LOGGER", _CaptureLogger(calls))

    readiness = run_async(service.get_readiness())

    assert readiness.status == "error"
    assert readiness.checks[0].model_dump() == {"name": "postgres", "status": "ok", "detail": None}
    assert readiness.checks[1].model_dump() == {"name": "redis", "status": "error", "detail": "redis unavailable"}
    assert calls == [
        (
            "System dependency probe failed",
            {
                "dependency": "redis",
                "timeout_seconds": 0.5,
                "exc_info": True,
            },
        )
    ]


def test_readiness_probes_run_concurrently_with_per_dependency_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    service = SystemStatusService(
        settings=build_settings(system={"health_timeout_seconds": 0.1}),
        health_port=_TimeoutBothPort(),
    )

    monkeypatch.setattr(system_services_module, "SYSTEM_HEALTH_LOGGER", _CaptureLogger(calls))

    started_at = time.perf_counter()
    readiness = run_async(service.get_readiness())
    elapsed = time.perf_counter() - started_at

    assert readiness.status == "error"
    assert tuple(check.model_dump() for check in readiness.checks) == (
        {"name": "postgres", "status": "error", "detail": "timeout"},
        {"name": "redis", "status": "error", "detail": "timeout"},
    )
    assert elapsed < 0.18
    assert len(calls) == 2


def test_system_status_exposes_integrity_queue_and_mode_fields() -> None:
    service = SystemStatusService(
        settings=build_settings(system={"max_queue_depth": 1}),
        health_port=_DegradedStatusPort(),
    )

    status = run_async(service.get_system_status())

    assert status.queue_health == "degraded"
    assert status.system_mode == "degraded"
    assert status.queue_depth_sync == 5
    assert status.drift_status == "drift_detected"
    assert status.last_invariant_check_at == datetime(2026, 4, 27, 10, 0, 0)
    assert status.state_hash is not None
    assert len(status.state_hash) == 64


def test_system_status_prefers_configured_recovery_mode_and_handles_hash_failure() -> None:
    service = SystemStatusService(
        settings=build_settings(system={"mode": "recovery"}),
        health_port=_BrokenSnapshotPort(),
    )

    status = run_async(service.get_system_status())

    assert status.system_mode == "recovery"
    assert status.queue_health == "ok"
    assert status.state_hash is None


def test_system_status_marks_queue_failed_for_dlq_or_stuck_jobs() -> None:
    service = SystemStatusService(
        settings=build_settings(system={"dlq_alert_threshold": 1}),
        health_port=_FailedQueuePort(),
    )

    status = run_async(service.get_system_status())

    assert status.queue_health == "failed"
    assert status.system_mode == "degraded"


def test_system_health_maps_component_and_adapter_statuses() -> None:
    service = SystemStatusService(
        settings=build_settings(),
        health_port=_ComponentStatusPort(),
    )

    health = run_async(service.get_system_health())

    assert health.backup == "failed"
    assert health.sync == "degraded"
    assert health.adapters["github"] == "failed"
    assert health.adapters["jira"] == "ok"
