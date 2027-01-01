from datetime import datetime
from app.models import Club, Event, Room

ACTIVE = ("pending", "published")


class FakeCatalogRepository:
    def __init__(self, clubs: list[Club] | None = None, rooms: list[Room] | None = None):
        self._clubs = {c.id: c for c in (clubs or [])}
        self._rooms = {r.id: r for r in (rooms or [])}

    def club(self, club_id: int) -> Club | None:
        return self._clubs.get(club_id)

    def room(self, room_id: int) -> Room | None:
        return self._rooms.get(room_id)


class FakeEventRepository:
    def __init__(self, events: list[Event] | None = None):
        self._events = events or []

    def find_overlapping(
            self,
            room_id: int,
            starts_at: datetime,
            ends_at: datetime,
            exclude_id: int | None = None,
    ) -> Event | None:
        for ev in self._events:
            if exclude_id is not None and ev.id == exclude_id:
                continue
            if ev.room_id != room_id:
                continue
            if ev.status not in ACTIVE:
                continue
            if ev.starts_at < ends_at and ev.ends_at > starts_at:
                return ev
        return None


class FakeUnitOfWork:
    def __init__(self, catalog: FakeCatalogRepository, events: FakeEventRepository):
        self.catalog = catalog
        self.events = events
        self.committed = False

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.committed = False
