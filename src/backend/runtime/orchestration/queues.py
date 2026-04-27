import asyncio
from collections.abc import Iterable
from typing import Any

from core.settings import get_settings
from taskiq import NoResultError, TaskiqMiddleware
from taskiq.kicker import AsyncKicker
from taskiq_redis import RedisStreamBroker


class ExponentialRetryMiddleware(TaskiqMiddleware):
    def __init__(
        self,
        *,
        default_retry_count: int,
        default_retry_label: bool,
        base_delay_seconds: float,
        max_delay_seconds: float,
        no_result_on_retry: bool = True,
        types_of_exceptions: Iterable[type[BaseException]] | None = None,
    ) -> None:
        self.default_retry_count = default_retry_count
        self.default_retry_label = default_retry_label
        self.base_delay_seconds = base_delay_seconds
        self.max_delay_seconds = max_delay_seconds
        self.no_result_on_retry = no_result_on_retry
        self.types_of_exceptions = types_of_exceptions

    async def on_error(self, message: Any, result: Any, exception: BaseException) -> None:
        if self.types_of_exceptions is not None and not isinstance(exception, tuple(self.types_of_exceptions)):
            return
        if isinstance(exception, NoResultError):
            return

        retry_on_error = message.labels.get("retry_on_error")
        if isinstance(retry_on_error, str):
            retry_on_error = retry_on_error.lower() == "true"
        if retry_on_error is None:
            retry_on_error = self.default_retry_label
        if not retry_on_error:
            return

        retries = int(message.labels.get("_retries", 0)) + 1
        max_retries = int(message.labels.get("max_retries", self.default_retry_count))
        if retries >= max_retries:
            return

        delay_seconds = min(self.base_delay_seconds * (2 ** max(0, retries - 1)), self.max_delay_seconds)
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)

        kicker: AsyncKicker[Any, Any] = AsyncKicker(
            task_name=message.task_name,
            broker=self.broker,
            labels=message.labels,
        ).with_task_id(message.task_id)
        kicker.with_labels(_retries=retries)
        await kicker.kiq(*message.args, **message.kwargs)
        if self.no_result_on_retry:
            result.error = NoResultError()


settings = get_settings()
retry_middleware = ExponentialRetryMiddleware(
    default_retry_count=settings.broker.taskiq_max_retries,
    default_retry_label=True,
    base_delay_seconds=settings.broker.taskiq_retry_base_delay_seconds,
    max_delay_seconds=settings.broker.taskiq_retry_max_delay_seconds,
)

sync_queue = RedisStreamBroker(
    url=settings.db.redis_url,
    queue_name=settings.broker.taskiq_sync_queue_name,
    consumer_group_name=settings.broker.taskiq_consumer_group_name,
).with_middlewares(retry_middleware)

backup_queue = RedisStreamBroker(
    url=settings.db.redis_url,
    queue_name=settings.broker.taskiq_backup_queue_name,
    consumer_group_name=settings.broker.taskiq_consumer_group_name,
).with_middlewares(retry_middleware)

__all__ = ["ExponentialRetryMiddleware", "backup_queue", "sync_queue"]
