from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from starlette.requests import Request

from app.admin import EventAdmin
from app.domain_events import EventRescheduled
from app.errors import Conflict, Forbidden
from app.models import OutboxMessage
from app.outbox import deliver_pending, get_outbox_stats, purge_delivered
from app.services.events import EventService
from app.services.registrations import RegistrationService
from app.uow import UnitOfWork

TOMSK = timezone(timedelta(hours=7))


class MemoryNotifier:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.fail = fail

    def send(self, recipient: str, subject: str, body: str) -> None:
        if self.fail:
            raise RuntimeError("SMTP server down")
        self.sent.append((recipient, subject, body))


def test_event_rescheduled_records_outbox_messages(session, world, make_event):
    event = make_event()
    uow = UnitOfWork(session)
    reg_service = RegistrationService(uow)
    reg_service.register(world["anna"], event.id)

    new_start = event.starts_at + timedelta(hours=2)
    new_end = event.ends_at + timedelta(hours=2)

    uow.record(EventRescheduled(event.id, new_start, new_end))
    uow.commit()

    messages = session.query(OutboxMessage).all()
    assert len(messages) == 1
    msg = messages[0]
    assert msg.kind == "event_rescheduled"
    assert msg.recipient == world["anna"].email
    assert event.title in msg.subject
    assert msg.sent_at is None


def test_outbox_delivery_success(session):
    uow = UnitOfWork(session)
    uow.outbox.add(
        kind="test",
        recipient="user@example.com",
        subject="Hello",
        body="World",
    )
    uow.commit()

    notifier = MemoryNotifier()
    delivered = deliver_pending(session, notifier)

    assert delivered == 1
    assert len(notifier.sent) == 1
    assert notifier.sent[0] == ("user@example.com", "Hello", "World")

    msg = session.query(OutboxMessage).first()
    assert msg.sent_at is not None
    assert msg.attempts == 0
    assert msg.last_error is None


def test_cancel_event_by_organizer_sends_notification_only_to_active(session, world, make_event):
    event = make_event()
    uow = UnitOfWork(session)
    reg_service = RegistrationService(uow)

    reg_service.register(world["anna"], event.id)
    reg_service.register(world["boris"], event.id)
    reg_service.cancel(world["boris"], event.id)

    event_service = EventService(uow)
    cancelled_event = event_service.cancel(world["irina"], event.id)
    assert cancelled_event.status == "cancelled"

    cancel_messages = session.query(OutboxMessage).where(OutboxMessage.kind == "event_cancelled").all()
    assert len(cancel_messages) == 1
    assert cancel_messages[0].recipient == world["anna"].email
    assert f"Отмена мероприятия: {event.title}" == cancel_messages[0].subject


def test_cancel_event_forbidden_for_stranger(session, world, make_event):
    event = make_event()
    uow = UnitOfWork(session)
    event_service = EventService(uow)
    with pytest.raises(Forbidden):
        event_service.cancel(world["anna"], event.id)


def test_cancel_already_cancelled_event_raises_conflict(session, world, make_event):
    event = make_event()
    uow = UnitOfWork(session)
    event_service = EventService(uow)
    event_service.cancel(world["irina"], event.id)

    with pytest.raises(Conflict):
        event_service.cancel(world["irina"], event.id)


def test_cancel_frees_room_for_new_event(session, world, make_event):
    event = make_event()
    uow = UnitOfWork(session)
    event_service = EventService(uow)

    event_service.cancel(world["irina"], event.id)

    new_data = {
        "title": "Новое мероприятие вместо отмененного",
        "description": "Описание",
        "club_id": world["it"].id,
        "room_id": world["small"].id,
        "starts_at": event.starts_at,
        "ends_at": event.ends_at,
        "capacity": 2,
    }
    created = event_service.create(world["irina"], new_data)
    assert created.id is not None
    assert created.title == "Новое мероприятие вместо отмененного"


def test_cancel_event_endpoint(client_for, world, make_event):
    event = make_event()
    organizer = client_for(world["irina"])
    resp = organizer.post(f"/api/events/{event.id}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_admin_panel_rescheduling_emits_event_and_outbox(session, world, make_event, monkeypatch):
    @contextmanager
    def _mock_session_local():
        yield session

    monkeypatch.setattr("app.admin.SessionLocal", _mock_session_local)

    event = make_event()
    uow = UnitOfWork(session)
    reg_service = RegistrationService(uow)
    reg_service.register(world["anna"], event.id)

    new_starts_at = event.starts_at + timedelta(days=1)
    new_ends_at = event.ends_at + timedelta(days=1)

    admin_view = EventAdmin()
    req = MagicMock(spec=Request)
    req.state = MagicMock()

    form_data = {
        "club": event.club_id,
        "room": event.room_id,
        "starts_at": new_starts_at,
        "ends_at": new_ends_at,
        "capacity": event.capacity,
    }

    await admin_view.on_model_change(form_data, event, is_created=False, request=req)
    await admin_view.after_model_change(form_data, event, is_created=False, request=req)

    messages = session.query(OutboxMessage).where(OutboxMessage.kind == "event_rescheduled").all()
    assert len(messages) == 1
    assert messages[0].recipient == world["anna"].email
    assert f"Перенос мероприятия: {event.title}" == messages[0].subject


def test_zero_seats_notification_sent_once_to_organizers(session, world, make_event):
    event = make_event(capacity=2)
    uow = UnitOfWork(session)
    reg_service = RegistrationService(uow)

    reg_service.register(world["anna"], event.id)
    zero_messages = session.query(OutboxMessage).where(OutboxMessage.kind == "zero_seats").all()
    assert len(zero_messages) == 0

    reg_service.register(world["boris"], event.id)
    zero_messages = session.query(OutboxMessage).where(OutboxMessage.kind == "zero_seats").all()
    assert len(zero_messages) == 1
    assert zero_messages[0].recipient == world["irina"].email
    assert f"Мест не осталось: {event.title}" == zero_messages[0].subject

    reg_service.cancel(world["boris"], event.id)

    reg_service.register(world["boris"], event.id)
    zero_messages_after = session.query(OutboxMessage).where(OutboxMessage.kind == "zero_seats").all()
    assert len(zero_messages_after) == 1


def test_purge_delivered_messages(session):
    now = datetime.now(timezone.utc)
    old_time = now - timedelta(days=35)
    recent_time = now - timedelta(days=5)

    msg_old_delivered = OutboxMessage(
        kind="test", recipient="1@tsu.ru", subject="s", body="b", sent_at=old_time, created_at=old_time
    )
    msg_recent_delivered = OutboxMessage(
        kind="test", recipient="2@tsu.ru", subject="s", body="b", sent_at=recent_time, created_at=recent_time
    )
    msg_old_pending = OutboxMessage(
        kind="test", recipient="3@tsu.ru", subject="s", body="b", sent_at=None, created_at=old_time, attempts=5
    )

    session.add_all([msg_old_delivered, msg_recent_delivered, msg_old_pending])
    session.commit()

    deleted = purge_delivered(session, older_than_days=30)
    assert deleted == 1

    remaining = session.query(OutboxMessage).all()
    remaining_recipients = {m.recipient for m in remaining}
    assert "1@tsu.ru" not in remaining_recipients
    assert "2@tsu.ru" in remaining_recipients
    assert "3@tsu.ru" in remaining_recipients


def test_outbox_stats_calculation(session):
    now = datetime.now(timezone.utc)

    session.add(
        OutboxMessage(
            kind="t",
            recipient="w1@tsu.ru",
            subject="s",
            body="b",
            attempts=0,
            created_at=now - timedelta(seconds=120),
        )
    )
    session.add(
        OutboxMessage(
            kind="t",
            recipient="w2@tsu.ru",
            subject="s",
            body="b",
            attempts=2,
            created_at=now - timedelta(seconds=60),
        )
    )
    session.add(
        OutboxMessage(
            kind="t",
            recipient="f1@tsu.ru",
            subject="s",
            body="b",
            attempts=5,
            created_at=now - timedelta(seconds=300),
        )
    )
    session.add(
        OutboxMessage(
            kind="t", recipient="d1@tsu.ru", subject="s", body="b", attempts=1, sent_at=now, created_at=now
        )
    )
    session.commit()

    stats = get_outbox_stats(session, max_attempts=5)
    assert stats["waiting"] == 2
    assert stats["failed"] == 1
    assert stats["oldest_pending_age_seconds"] is not None
    assert 110 <= stats["oldest_pending_age_seconds"] <= 130


def test_outbox_stats_endpoint_auth(client_for, world):
    anon = client_for(None)
    resp = anon.get("/api/admin/outbox-stats")
    assert resp.status_code == 401

    student = client_for(world["anna"])
    resp = student.get("/api/admin/outbox-stats")
    assert resp.status_code == 403

    organizer = client_for(world["irina"])
    resp = organizer.get("/api/admin/outbox-stats")
    assert resp.status_code == 403

    admin = client_for(world["admin"])
    resp = admin.get("/api/admin/outbox-stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "waiting" in data
    assert "failed" in data
    assert "oldest_pending_age_seconds" in data