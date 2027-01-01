import pytest
from tests.conftest import in_days


def test_login_same_response_for_wrong_password_and_nonexistent_email(client_for):
    """Вход: неверный пароль и несуществующий email — одинаковый ответ (401 и тело)"""
    client = client_for()
    resp_unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody_exists_12345@test.local", "password": "any-password"},
    )
    resp_wrong_password = client.post(
        "/api/auth/login",
        json={"email": "anna@test.local", "password": "incorrect-password"},
    )

    assert resp_unknown_email.status_code == 401
    assert resp_wrong_password.status_code == 401
    assert resp_unknown_email.json() == resp_wrong_password.json()
    assert resp_unknown_email.json()["detail"] == "Неверный email или пароль"


def test_logout_invalidates_session_and_subsequent_requests_return_401(client_for, world):
    """Выход: после него обращение к защищенному эндпоинту возвращает 401"""
    client = client_for(world["anna"])

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == world["anna"].email

    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code == 204

    me_after = client.get("/api/auth/me")
    assert me_after.status_code == 401


def test_my_registrations_only_active_sorted_by_starts_at_and_no_strangers(client_for, world, make_event):
    """GET /api/me/registrations: только активные, по возрастанию времени, без чужих"""
    anna = client_for(world["anna"])
    boris = client_for(world["boris"])

    ev_later = make_event(title="Поздняя лекция", starts_at=in_days(5, 18), ends_at=in_days(5, 20))
    ev_earlier = make_event(title="Ранняя лекция", starts_at=in_days(1, 18), ends_at=in_days(1, 20))
    ev_cancelled = make_event(title="Отменяемая лекция", starts_at=in_days(3, 18), ends_at=in_days(3, 20))
    ev_stranger = make_event(title="Лекция Бориса", starts_at=in_days(2, 18), ends_at=in_days(2, 20))

    assert boris.post(f"/api/events/{ev_stranger.id}/registrations").status_code == 201

    assert anna.post(f"/api/events/{ev_later.id}/registrations").status_code == 201
    assert anna.post(f"/api/events/{ev_earlier.id}/registrations").status_code == 201
    assert anna.post(f"/api/events/{ev_cancelled.id}/registrations").status_code == 201

    assert anna.delete(f"/api/events/{ev_cancelled.id}/registrations/me").status_code == 204

    res = anna.get("/api/me/registrations")
    assert res.status_code == 200
    regs = res.json()

    event_ids = [r["event_id"] for r in regs]
    assert ev_stranger.id not in event_ids

    assert ev_cancelled.id not in event_ids
    assert len(regs) == 2

    assert regs[0]["event_id"] == ev_earlier.id
    assert regs[1]["event_id"] == ev_later.id