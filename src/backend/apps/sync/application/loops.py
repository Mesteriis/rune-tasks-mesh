import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from apps.sync.contracts import SyncRunRead
from apps.sync.domain import SyncConflictStrategy
from apps.tasks.domain import ExternalProvider

SyncOnce = Callable[[ExternalProvider, datetime, SyncConflictStrategy], Awaitable[SyncRunRead]]


@dataclass(slots=True)
class PeriodicPullLoop:
    provider: ExternalProvider
    since: datetime
    interval_seconds: float
    strategy: SyncConflictStrategy
    sync_once: SyncOnce

    async def run(self, stop_event: asyncio.Event) -> None:
        next_since = self.since
        while not stop_event.is_set():
            await self.sync_once(self.provider, next_since, self.strategy)
            next_since = datetime.now(UTC)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=self.interval_seconds)
            except TimeoutError:
                continue


__all__ = ["PeriodicPullLoop", "SyncOnce"]
