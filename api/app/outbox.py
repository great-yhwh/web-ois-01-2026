import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.notifier import Notifier
from app.repositories import OutboxRepository

logger = logging.getLogger("app.outbox")

BATCH = 20
MAX_ATTEMPTS = 5
INTERVAL = 2.0

def deliver_pending(session: Session, notifier: Notifier, *, skip_locked: bool = True) -> int:
    delivered = 0
    repo = OutboxRepository(session)
    for msg in repo.take_pending(limit=BATCH, max_attempts=MAX_ATTEMPTS, skip_locked=skip_locked):
        try:
            notifier.send(recipient=msg.recipient, subject=msg.subject, body=msg.body)
            msg.sent_at = datetime.now(timezone.utc)
            msg.last_error = None
            delivered += 1
        except Exception as exc:
            msg.attempts += 1
            msg.last_error = str(exc)
            logger.warning("Ошибка отправки сообщения %s: %s", msg.id, exc)
    session.commit()
    return delivered

async def deliver_once(notifier: Notifier) -> int:
    with SessionLocal() as session:
        return deliver_pending(session, notifier)


async def run_outbox(notifier: Notifier, *, interval: float = INTERVAL) -> None:
    while True:
        try:
            await deliver_once(notifier)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.exception("Ошибка цикла outbox: %s", exc)
        await asyncio.sleep(interval)


def purge_delivered(session: Session, older_than_days: int = 30) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    repo = OutboxRepository(session)
    count = repo.purge_delivered(cutoff)
    session.commit()
    return count


def get_outbox_stats(session: Session, max_attempts: int = MAX_ATTEMPTS) -> dict:
    repo = OutboxRepository(session)
    return repo.stats(max_attempts=max_attempts)