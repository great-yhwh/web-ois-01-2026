import asyncio
import json
import logging
from dataclasses import dataclass, field

import psycopg
from sqlalchemy import select, func, make_url
from sqlalchemy.orm import Session

from app.db import DATABASE_URL
from app.models import FREE_SEATS, Event

CHANNEL = "seats"
logger= logging.getLogger("app.live")

LISTEN_DSN = make_url(DATABASE_URL).set(drivername="postgresql").render_as_string(hide_password=False)

def notify_seats(session: Session, event_id: int) -> None:
    event = session.get(Event, event_id)
    if event is None:
        return

    if event.status in ("cancelled", "rejected"):
        free = 0
    else:
        free = session.scalar(select(FREE_SEATS).where(Event.id == event_id)) or 0

    payload = json.dumps({
        "event_id": event_id,
        "free_seats": max(0, free),
        "status": event.status,
    })
    session.execute(select(func.pg_notify(CHANNEL, payload)))

def seats_snapshot(session: Session) -> list[dict]:
    rows = session.execute(
        select(Event.id, FREE_SEATS).where(Event.status == "published", Event.starts_at > func.now())
    ).all()
    return [{"event_id": event_id, "free_seats": free} for event_id, free in rows]

@dataclass(eq=False)
class Subscription:
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    dropped: bool = False


class SeatsHub:

    def __init__(self) -> None:
        self._subscriptions: set[Subscription] = set()

    @property
    def size(self) -> int:
        return len(self._subscriptions)

    def subscribe(self) -> Subscription:
        subscription = Subscription()
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(self, payload: str) -> None:
        for subscription in list(self._subscriptions):
            try:
                subscription.queue.put_nowait(payload)
            except asyncio.QueueFull:
                subscription.dropped = True
                self._subscriptions.discard(subscription)

    async def listen(self) -> None:
        """Одно соединение LISTEN на весь процесс. Оборвалось — через 2 секунды заново."""
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(LISTEN_DSN, autocommit=True) as conn:
                    await conn.execute(f"LISTEN {CHANNEL}")
                    logger.info("live: слушаю канал %s", CHANNEL)
                    async for notify in conn.notifies():
                        self.publish(notify.payload)
            except psycopg.OperationalError as exc:
                logger.warning("live: нет соединения с базой (%s), повтор через 2 с", exc)
                await asyncio.sleep(2)


class ViewersHub:
    """Учёт уникальных зрителей (вкладок) мероприятий в памяти процесса."""

    def __init__(self) -> None:
        self._events: dict[int, dict[str, set[asyncio.Queue[int]]]] = {}

    def add(self, event_id: int, client_id: str) -> tuple[asyncio.Queue[int], int]:
        queue: asyncio.Queue[int] = asyncio.Queue()
        if event_id not in self._events:
            self._events[event_id] = {}
        if client_id not in self._events[event_id]:
            self._events[event_id][client_id] = set()

        self._events[event_id][client_id].add(queue)
        count = len(self._events[event_id])
        self._notify(event_id, count)
        return queue, count

    def remove(self, event_id: int, client_id: str, queue: asyncio.Queue[int]) -> None:
        if event_id in self._events and client_id in self._events[event_id]:
            self._events[event_id][client_id].discard(queue)
            if not self._events[event_id][client_id]:
                del self._events[event_id][client_id]
            if not self._events[event_id]:
                del self._events[event_id]

        count = len(self._events.get(event_id, {}))
        self._notify(event_id, count)

    def _notify(self, event_id: int, count: int) -> None:
        for client_queues in self._events.get(event_id, {}).values():
            for q in list(client_queues):
                try:
                    q.put_nowait(count)
                except Exception:
                    pass


hub = SeatsHub()
viewers_hub = ViewersHub()
