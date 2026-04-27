import importlib
import sys

import pytest
from tests.helpers import build_settings


def test_runtime_orchestration_exports_broker_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    settings = build_settings(
        db={"redis_url": "redis://cache.example:6379/7"},
        broker={
            "taskiq_queue_name": "fullstack-template:test",
            "taskiq_consumer_group_name": "fullstack-template:consumer",
        },
    )

    monkeypatch.setattr("core.settings.get_settings", lambda: settings)
    monkeypatch.setattr(
        "taskiq_redis.RedisStreamBroker",
        lambda *, url, queue_name, consumer_group_name: {
            "url": url,
            "queue_name": queue_name,
            "consumer_group_name": consumer_group_name,
        },
    )
    sys.modules.pop("runtime.orchestration.broker", None)
    sys.modules.pop("runtime.orchestration", None)

    runtime_orchestration_module = importlib.import_module("runtime.orchestration")

    assert runtime_orchestration_module.broker == {
        "url": "redis://cache.example:6379/7",
        "queue_name": "fullstack-template:test",
        "consumer_group_name": "fullstack-template:consumer",
    }


def test_runtime_orchestration_task_queues_use_dedicated_streams(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = build_settings(
        db={"redis_url": "redis://cache.example:6379/7"},
        broker={
            "taskiq_queue_name": "runa-task-mesh:default",
            "taskiq_sync_queue_name": "runa-task-mesh:sync-test",
            "taskiq_backup_queue_name": "runa-task-mesh:backup-test",
            "taskiq_consumer_group_name": "runa-task-mesh:consumer-test",
        },
    )

    class _FakeBroker:
        def __init__(self, *, url: str, queue_name: str, consumer_group_name: str) -> None:
            self.url = url
            self.queue_name = queue_name
            self.consumer_group_name = consumer_group_name
            self.middlewares: list[object] = []

        def with_middlewares(self, *middlewares: object) -> "_FakeBroker":
            self.middlewares.extend(middlewares)
            return self

    monkeypatch.setattr("core.settings.get_settings", lambda: settings)
    monkeypatch.setattr("taskiq_redis.RedisStreamBroker", _FakeBroker)
    sys.modules.pop("runtime.orchestration.queues", None)
    sys.modules.pop("runtime.orchestration.broker", None)
    sys.modules.pop("runtime.orchestration", None)

    queues_module = importlib.import_module("runtime.orchestration.queues")

    assert queues_module.sync_queue.queue_name == "runa-task-mesh:sync-test"
    assert queues_module.backup_queue.queue_name == "runa-task-mesh:backup-test"
    assert queues_module.sync_queue.middlewares
    assert queues_module.backup_queue.middlewares
