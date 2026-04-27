import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from core.events import EventEnvelope, event_dispatcher
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from apps.sync.api.deps import SyncCommandServiceDep
from apps.sync.contracts import NormalizedExternalTaskIn, SyncResultRead, SyncRunRead, SyncRunRequest, SyncStatusRead
from apps.tasks.domain import ExternalProvider

router = APIRouter()
events_router = APIRouter(prefix="/events")
sync_router = APIRouter(prefix="/sync")


def _format_sse(event: EventEnvelope) -> str:
    payload = {
        "type": event.name,
        "occurred_at": event.occurred_at.isoformat(),
        "payload": event.payload,
    }
    return f"event: {event.name}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"


async def _event_stream(request: Request) -> AsyncIterator[str]:
    yield 'event: stream_ready\ndata: {"type":"stream_ready"}\n\n'
    async with event_dispatcher.subscribe() as queue:
        while not await request.is_disconnected():
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15)
            except TimeoutError:
                yield ": keepalive\n\n"
                continue
            yield _format_sse(event)


@events_router.get("/stream", tags=["events:read"])
async def stream_events(request: Request) -> StreamingResponse:
    return StreamingResponse(_event_stream(request), media_type="text/event-stream")


@sync_router.post("/external-updates", response_model=SyncResultRead, tags=["sync:write"])
async def ingest_external_update(
    payload: NormalizedExternalTaskIn,
    command_service: SyncCommandServiceDep,
) -> SyncResultRead:
    return await command_service.ingest_external_update(payload)


@sync_router.post("/providers/{provider}/pull", response_model=SyncRunRead, tags=["sync:write"])
async def pull_provider_updates(
    provider: ExternalProvider,
    payload: SyncRunRequest,
    command_service: SyncCommandServiceDep,
) -> SyncRunRead:
    return await command_service.pull_provider_updates(
        provider=provider,
        since=payload.since,
        strategy=payload.strategy,
    )


@sync_router.get("/status", response_model=SyncStatusRead, tags=["sync:read"])
async def read_sync_status(command_service: SyncCommandServiceDep) -> SyncStatusRead:
    return await command_service.read_status()


@sync_router.post("/groups/{group_id}/run", response_model=tuple[SyncRunRead, ...], tags=["sync:write"])
async def run_group_sync(
    group_id: UUID,
    payload: SyncRunRequest,
    command_service: SyncCommandServiceDep,
) -> tuple[SyncRunRead, ...]:
    return await command_service.run_group_sync(group_id=group_id, since=payload.since, strategy=payload.strategy)


router.include_router(events_router)
router.include_router(sync_router)


__all__ = ["router"]
