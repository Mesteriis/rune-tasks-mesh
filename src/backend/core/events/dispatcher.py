import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(slots=True, frozen=True)
class EventEnvelope:
    name: str
    occurred_at: datetime
    payload: dict[str, object]


class AsyncEventDispatcher:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[EventEnvelope]] = set()
        self._lock = asyncio.Lock()

    async def publish(self, name: str, payload: dict[str, object]) -> None:
        event = EventEnvelope(name=name, occurred_at=datetime.now(UTC), payload=payload)
        async with self._lock:
            subscribers = tuple(self._subscribers)

        for subscriber in subscribers:
            subscriber.put_nowait(event)

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[EventEnvelope]]:
        queue: asyncio.Queue[EventEnvelope] = asyncio.Queue(maxsize=100)
        async with self._lock:
            self._subscribers.add(queue)
        try:
            yield queue
        finally:
            async with self._lock:
                self._subscribers.discard(queue)


event_dispatcher = AsyncEventDispatcher()

__all__ = ["AsyncEventDispatcher", "EventEnvelope", "event_dispatcher"]
