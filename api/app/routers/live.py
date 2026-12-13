import asyncio
from collections.abc import AsyncIterable
import uuid

from fastapi import APIRouter, Query
from fastapi.sse import EventSourceResponse, ServerSentEvent
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from app.db import SessionLocal
from app.live import hub, seats_snapshot, viewers_hub

router = APIRouter(prefix="/api/live", tags=["Реальное время"])

def load_snapshot() -> list[dict]:
    with SessionLocal() as session:
        return seats_snapshot(session)

@router.get("/seats", response_class=EventSourceResponse, summary="Поток свободных мест")
async def seats_stream() -> AsyncIterable[ServerSentEvent]:
    subscription = hub.subscribe()
    try:
        snapshot = await run_in_threadpool(load_snapshot)
        yield ServerSentEvent(event="snapshot", data=snapshot, retry=3000)
        while not (subscription.dropped and subscription.queue.empty()):
            payload = await subscription.queue.get()
            yield ServerSentEvent(event="seats", raw_data=payload)
    finally:
        hub.unsubscribe(subscription)


@router.get("/events/{event_id}/viewers", response_class=EventSourceResponse, summary="Поток числа зрителей")
async def viewers_stream(
        event_id: int,
        request: Request,
        client_id: str = Query(default_factory=lambda: str(uuid.uuid4())),
) -> AsyncIterable[ServerSentEvent]:
    queue, initial_count = viewers_hub.add(event_id, client_id)
    try:
        yield ServerSentEvent(event="viewers", data={"count": initial_count}, retry=3000)
        while True:
            if await request.is_disconnected():
                break
            try:
                count = await asyncio.wait_for(queue.get(), timeout=2.0)
                yield ServerSentEvent(event="viewers", data={"count": count})
            except asyncio.TimeoutError:
                continue
    except asyncio.CancelledError:
        raise
    finally:
        viewers_hub.remove(event_id, client_id, queue)
