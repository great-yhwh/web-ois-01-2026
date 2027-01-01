from datetime import datetime, timedelta, timezone
import pytest

from app.errors import Conflict, NotFound
from app.models import Club, Event, Room
from app.services.events import EventService
from app.services.registrations import RegistrationService
from app.services.users import UserService
from app.uow import UnitOfWork
from tests.conftest import in_days
from tests.fakes import FakeCatalogRepository, FakeEventRepository, FakeUnitOfWork


def test_moderate_publish_success(session, world, make_event):
    """Модерация: pending -> published"""
    event = make_event(status="pending")
    service = EventService(UnitOfWork(session))

    res = service.moderate(event.id, "published")
    assert res.status == "published"


def test_moderate_reject_success(session, world, make_event):
    """Модерация: pending -> rejected"""
    event = make_event(status="pending")
    service = EventService(UnitOfWork(session))

    res = service.moderate(event.id, "rejected")
    assert res.status == "rejected"


def test_moderate_already_moderated_conflict(session, world, make_event):
    """Повторная модерация (из published или rejected) вызывает Conflict"""
    event = make_event(status="published")
    service = EventService(UnitOfWork(session))

    with pytest.raises(Conflict) as exc:
        service.moderate(event.id, "published")
    assert "Нельзя промодерировать" in str(exc.value)


def test_moderate_not_found(session):
    """Модерация несуществующего мероприятия вызывает NotFound"""
    service = EventService(UnitOfWork(session))
    with pytest.raises(NotFound):
        service.moderate(999999, "published")



def test_moderate_br11_time_boundaries_with_clock(session, world, make_event):
    """BR-11: границы времени начала мероприятия при модерации в published.
    Мероприятие создано В БУДУЩЕМ
    """
    event = make_event(status="pending", starts_at=in_days(2, 14), ends_at=in_days(2, 16))
    t_start = event.starts_at

    clock_before = lambda: t_start - timedelta(minutes=1)
    service_before = EventService(UnitOfWork(session), now=clock_before)
    published_event = service_before.moderate(event.id, "published")
    assert published_event.status == "published"

    event.status = "pending"
    session.flush()

    clock_exact = lambda: t_start
    service_exact = EventService(UnitOfWork(session), now=clock_exact)
    with pytest.raises(Conflict) as exc:
        service_exact.moderate(event.id, "published")
    assert "Нельзя опубликовать мероприятие, которое уже началось" in str(exc.value)

    clock_after = lambda: t_start + timedelta(minutes=1)
    service_after = EventService(UnitOfWork(session), now=clock_after)
    with pytest.raises(Conflict) as exc:
        service_after.moderate(event.id, "published")
    assert "Нельзя опубликовать мероприятие, которое уже началось" in str(exc.value)


def test_registration_br4_boundaries_with_clock(session, world, make_event):
    """BR-4: границы времени начала при записи студента на мероприятие.
    Мероприятие В БУДУЩЕМ
    """
    event = make_event(status="published", starts_at=in_days(3, 10), ends_at=in_days(3, 12))
    t_start = event.starts_at
    user = world["anna"]

    service_exact = RegistrationService(UnitOfWork(session), now=lambda: t_start)
    with pytest.raises(Conflict) as exc:
        service_exact.register(user, event.id)
    assert "уже началось" in str(exc.value)

    service_after = RegistrationService(UnitOfWork(session), now=lambda: t_start + timedelta(minutes=1))
    with pytest.raises(Conflict) as exc:
        service_after.register(user, event.id)
    assert "уже началось" in str(exc.value)

    service_before = RegistrationService(UnitOfWork(session), now=lambda: t_start - timedelta(minutes=1))
    reg = service_before.register(user, event.id)
    assert reg.status == "active"


def test_cancel_registration_br5_boundaries_with_clock(session, world, make_event):
    """BR-5: границы времени начала при отмене своей записи.
    Мероприятие В БУДУЩЕМ
    """
    event = make_event(status="published", starts_at=in_days(4, 18), ends_at=in_days(4, 20))
    t_start = event.starts_at
    user = world["anna"]

    reg_service = RegistrationService(UnitOfWork(session), now=lambda: t_start - timedelta(hours=1))
    reg_service.register(user, event.id)

    cancel_exact = RegistrationService(UnitOfWork(session), now=lambda: t_start)
    with pytest.raises(Conflict) as exc:
        cancel_exact.cancel(user, event.id)
    assert "уже началось" in str(exc.value)

    cancel_after = RegistrationService(UnitOfWork(session), now=lambda: t_start + timedelta(minutes=1))
    with pytest.raises(Conflict) as exc:
        cancel_after.cancel(user, event.id)
    assert "уже началось" in str(exc.value)

    cancel_before = RegistrationService(UnitOfWork(session), now=lambda: t_start - timedelta(minutes=1))
    cancel_before.cancel(user, event.id)

    assert reg_service.uow.registrations.find_active(event.id, user.id) is None



def test_fake_check_rules_br1_capacity_exceeds_room():
    """BR-1 на подделках: вместимость больше вместимости зала"""
    club = Club(id=1, name="IT", slug="it")
    room = Room(id=1, name="Малый", building="А", capacity=10)

    uow = FakeUnitOfWork(
        catalog=FakeCatalogRepository(clubs=[club], rooms=[room]),
        events=FakeEventRepository(events=[]),
    )
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 1,
        "capacity": 20,  # Зал только на 10
        "starts_at": datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
        "ends_at": datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
    }

    with pytest.raises(Conflict) as exc:
        service.check_rules(data)
    assert "вмещает 10" in str(exc.value)


def test_fake_check_rules_br6_time_overlap():
    """BR-6 / BR-7 на подделках: пересечение по времени в одной аудитории"""
    club = Club(id=1, name="IT", slug="it")
    room = Room(id=1, name="Малый", building="А", capacity=50)

    existing_event = Event(
        id=10,
        club_id=1,
        room_id=1,
        status="published",
        title="Существующая лекция",
        starts_at=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
        ends_at=datetime(2026, 12, 1, 14, 0, tzinfo=timezone.utc),
    )

    uow = FakeUnitOfWork(
        catalog=FakeCatalogRepository(clubs=[club], rooms=[room]),
        events=FakeEventRepository(events=[existing_event]),
    )
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 1,
        "capacity": 30,
        "starts_at": datetime(2026, 12, 1, 13, 0, tzinfo=timezone.utc),
        "ends_at": datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc),
    }

    with pytest.raises(Conflict) as exc:
        service.check_rules(data)
    assert "занята" in str(exc.value)



def test_user_service_registration_and_duplicate(session):
    """Тест UserService.register: создание и защита от дубликата email"""
    service = UserService(UnitOfWork(session))

    user = service.register("unique.student@test.local", "Студент Тест", "secure_password_123")
    assert user.id is not None
    assert user.email == "unique.student@test.local"

    with pytest.raises(Conflict) as exc:
        service.register("unique.student@test.local", "Студент Клон", "another_password_123")
    assert "уже зарегистрирован" in str(exc.value)
