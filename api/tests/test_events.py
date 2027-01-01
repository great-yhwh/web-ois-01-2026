import pytest

from tests.conftest import in_days

def new_event(world, **fields) -> dict:
    body = {
        "title": "Новая лекция", "club_id": world["it"].id, "room_id": world["small"].id,
        "starts_at": in_days(2, 18).isoformat(), "ends_at": in_days(2, 20).isoformat(), "capacity": 2,
    }

    return body | fields

def test_organizer_creates_pending_event(client_for, world):
    response = client_for(world["irina"]).post("/api/events", json=new_event(world))
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["free_seats"] == 2

@pytest.mark.parametrize(
    ("start", "end", "code"),
    [
        (18, 20, 409),
        (19, 21, 409),
        (17, 19, 409),
        (20, 22, 201),
        (16, 18, 201),
    ],
)
def test_room_overlap(client_for, world, make_event, start, end, code):
    make_event(title="Занято", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    body = new_event(world, starts_at=in_days(2, start).isoformat(), ends_at=in_days(2, end).isoformat())
    response = client_for(world["irina"]).post("/api/events", json=body)
    assert response.status_code == code
    if code == 409:
        assert "Занято" in response.json()["detail"]

def test_cancelled_event_does_not_hold_room(client_for, world, make_event):
    make_event(status="cancelled", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    assert client_for(world["irina"]).post("/api/events", json=new_event(world)).status_code == 201

def test_capacity_not_above_room(client_for, world):
    response = client_for(world["irina"]).post("/api/events", json=new_event(world, capacity=3))
    assert response.status_code == 409
    assert "вмещает 2" in response.json()["detail"]

def test_end_after_start(client_for, world):
    body = new_event(world, starts_at=in_days(2, 20).isoformat(), ends_at=in_days(2, 18).isoformat())
    assert client_for(world["irina"]).post("/api/events", json=body).status_code == 422

def test_afisha_shows_only_published(client_for, make_event):
    make_event(title="Опубликовано")
    make_event(title="На модерации", status="pending", starts_at=in_days(3, 18), ends_at=in_days(3, 20))
    titles = [item["title"] for item in client_for().get("/api/events").json()["items"]]
    assert titles == ["Опубликовано"]

@pytest.mark.parametrize(("who", "code"), [(None, 404), ("anna", 404), ("gleb", 404), ("irina", 200), ("admin", 200)])
def test_unpublished_visible_only_to_own(client_for, world, make_event, who, code):
    event = make_event(status="pending")
    client = client_for(world[who] if who else None)
    assert client.get(f"/api/events/{event.id}").status_code == code


def test_patch_event_br1_capacity_exceeds_room(client_for, world, make_event):
    """BR-1 при PATCH: Вместимость не может превышать вместимость аудитории (small = 2)"""
    event = make_event(capacity=2)
    response = client_for(world["irina"]).patch(
        f"/api/events/{event.id}",
        json={"capacity": 5},
    )
    assert response.status_code == 409
    assert "вмещает 2" in response.json()["detail"]


def test_patch_event_br6_ends_before_starts(client_for, world, make_event):
    """BR-6 при PATCH: Окончание должно быть позже начала"""
    event = make_event()
    response = client_for(world["irina"]).patch(
        f"/api/events/{event.id}",
        json={
            "starts_at": in_days(2, 20).isoformat(),
            "ends_at": in_days(2, 18).isoformat(),
        },
    )
    assert response.status_code == 422


def test_patch_event_br7_room_overlap_with_other_event(client_for, world, make_event):
    """BR-7 при PATCH: Нельзя пересечься с другим мероприятием в той же комнате"""
    make_event(title="Другая лекция", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    target_event = make_event(title="Моя лекция", starts_at=in_days(3, 18), ends_at=in_days(3, 20))

    response = client_for(world["irina"]).patch(
        f"/api/events/{target_event.id}",
        json={
            "starts_at": in_days(2, 19).isoformat(),
            "ends_at": in_days(2, 21).isoformat(),
        },
    )
    assert response.status_code == 409
    assert "Аудитория" in response.json()["detail"]
    assert "занята" in response.json()["detail"]


def test_patch_event_br8_forbidden_for_other_club_organizer(client_for, world, make_event):
    """BR-8 при PATCH: Организатор чужого клуба не может менять чужое мероприятие (403)."""
    event = make_event()
    response = client_for(world["gleb"]).patch(
        f"/api/events/{event.id}",
        json={"title": "Попытка взлома"},
    )
    assert response.status_code == 403


def test_patch_event_shift_within_self_does_not_conflict(client_for, world, make_event):
    """Изменение не пересекается само с собой: сдвиг на час внутри своего времени — 200"""
    event = make_event(starts_at=in_days(2, 18), ends_at=in_days(2, 22))

    response = client_for(world["irina"]).patch(
        f"/api/events/{event.id}",
        json={
            "starts_at": in_days(2, 19).isoformat(),
            "ends_at": in_days(2, 21).isoformat(),
        },
    )
    assert response.status_code == 200
    assert response.json()["starts_at"] == in_days(2, 19).isoformat()


def test_delete_event_forbidden_for_non_owner(client_for, world, make_event):
    """DELETE /api/events/{id}: только свои (чужой организатор — 403)"""
    event = make_event()
    response = client_for(world["gleb"]).delete(f"/api/events/{event.id}")
    assert response.status_code == 403


def test_delete_event_cascades_registrations(client_for, world, make_event, session):
    """DELETE /api/events/{id}: записи удаляются вместе с мероприятием"""

    event = make_event()
    reg_res = client_for(world["anna"]).post(f"/api/events/{event.id}/registrations")
    assert reg_res.status_code == 201

    my_regs = client_for(world["anna"]).get("/api/me/registrations").json()
    assert any(r["event_id"] == event.id for r in my_regs)

    del_res = client_for(world["irina"]).delete(f"/api/events/{event.id}")
    assert del_res.status_code == 204

    my_regs_after = client_for(world["anna"]).get("/api/me/registrations").json()
    assert not any(r["event_id"] == event.id for r in my_regs_after)
