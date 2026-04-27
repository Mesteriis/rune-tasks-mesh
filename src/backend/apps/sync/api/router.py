import asyncio
import json
from collections.abc import AsyncIterator

from core.events import EventEnvelope, event_dispatcher
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/events")


def _format_sse(event: EventEnvelope) -> str:
    payload = {
        "type": event.name,
        "occurred_at": event.occurred_at.isoformat(),
        "payload": event.payload,
    }
    return f"event: {event.name}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"


async def _event_stream(request: Request) -> AsyncIterator[str]:
    yield "event: stream_ready\ndata: {\"type\":\"stream_ready\"}\n\n"
    async with event_dispatcher.subscribe() as queue:
        while not await request.is_disconnected():
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15)
            except TimeoutError:
                yield ": keepalive\n\n"
                continue
            yield _format_sse(event)


@router.get("/stream", tags=["events:read"])
async def stream_events(request: Request) -> StreamingResponse:
    return StreamingResponse(_event_stream(request), media_type="text/event-stream")


__all__ = ["router"]
