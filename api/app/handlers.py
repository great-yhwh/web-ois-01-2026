from __future__ import annotations

import logging
from datetime import timedelta, timezone
from typing import TYPE_CHECKING, Callable

from app.domain_events import DomainEvent, EventCancelled, EventRescheduled, SeatsChanged
from app.live import notify_seats

if TYPE_CHECKING:
    from app.uow import UnitOfWork

logger = logging.getLogger("app.handlers")
TOMSK = timezone(timedelta(hours=7))


def publish_seats(event: SeatsChanged, uow: UnitOfWork) -> None:
    notify_seats(uow.session, event.event_id)


def notify_participants_about_new_time(event: EventRescheduled, uow: UnitOfWork) -> None:
    ev = uow.events.get(event.event_id)
    if ev is None:
        return
    start = event.new_starts_at.astimezone(TOMSK).strftime("%d.%m.%Y %H:%M")
    end = event.new_ends_at.astimezone(TOMSK).strftime("%H:%M")
    for _, participant in uow.registrations.participants(event.event_id):
        uow.outbox.add(
            kind="event_rescheduled",
            recipient=participant.email,
            subject=f"Перенос мероприятия: {ev.title}",
            body=f"Мероприятие «{ev.title}» перенесено на {start}–{end} (Томск).",
        )


def notify_participants_about_cancellation(event: EventCancelled, uow: UnitOfWork) -> None:
    ev = uow.events.get(event.event_id)
    if ev is None:
        return
    for _, participant in uow.registrations.participants(event.event_id):
        uow.outbox.add(
            kind="event_cancelled",
            recipient=participant.email,
            subject=f"Отмена мероприятия: {ev.title}",
            body=f"Мероприятие «{ev.title}» отменено организатором.",
        )


def notify_organizers_if_seats_exhausted(event: SeatsChanged, uow: UnitOfWork) -> None:
    ev = uow.events.get(event.event_id)
    if ev is None:
        return

    active_count = uow.registrations.count_active(event.event_id)
    if active_count >= ev.capacity:
        subject = f"Мест не осталось: {ev.title}"
        if uow.outbox.exists(kind="zero_seats", subject=subject):
            return

        club = uow.catalog.club(ev.club_id)
        organizers = club.organizers if club else []
        for organizer in organizers:
            uow.outbox.add(
                kind="zero_seats",
                recipient=organizer.email,
                subject=subject,
                body=f"На мероприятие «{ev.title}» закончились свободные места.",
            )


HANDLERS: dict[type[DomainEvent], list[Callable[[DomainEvent, UnitOfWork], None]]] = {
    SeatsChanged: [publish_seats, notify_organizers_if_seats_exhausted],
    EventRescheduled: [notify_participants_about_new_time],
    EventCancelled: [notify_participants_about_cancellation],
}