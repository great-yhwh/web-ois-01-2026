from dataclasses import dataclass
from datetime import datetime


class DomainEvent:
    pass


@dataclass
class SeatsChanged(DomainEvent):
    event_id: int


@dataclass
class EventRescheduled(DomainEvent):
    event_id: int
    new_starts_at: datetime
    new_ends_at: datetime


@dataclass
class EventCancelled(DomainEvent):
    event_id: int