import asyncio
import signal

from core.settings import get_settings

from runtime.orchestration.jobs import run_backup


async def run_backup_scheduler(stop_event: asyncio.Event | None = None) -> None:
    settings = get_settings()
    shutdown = stop_event or asyncio.Event()

    while not shutdown.is_set():
        await run_backup.kiq()
        try:
            await asyncio.wait_for(shutdown.wait(), timeout=settings.backup.interval_seconds)
        except TimeoutError:
            continue


async def _main() -> None:
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stop_event.set)
    await run_backup_scheduler(stop_event)


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()


__all__ = ["main", "run_backup_scheduler"]
