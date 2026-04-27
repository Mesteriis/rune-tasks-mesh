from core.settings import get_settings
from taskiq import SimpleRetryMiddleware
from taskiq_redis import RedisStreamBroker

settings = get_settings()
retry_middleware = SimpleRetryMiddleware(default_retry_count=3, default_retry_label=True)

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

__all__ = ["backup_queue", "sync_queue"]
