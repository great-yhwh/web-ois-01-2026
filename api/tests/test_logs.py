import json
import logging
from starlette.testclient import TestClient

from app.main import app
from app.settings import Settings


def test_registration_rejection_logs_reason(client_for, world, make_event, caplog):
    """Отказ записи по любой причине логируется с полем reason"""
    event = make_event(capacity=1)
    anna = client_for(world["anna"])
    boris = client_for(world["boris"])

    with caplog.at_level(logging.WARNING, logger="app.registrations"):
        assert anna.post(f"/api/events/{event.id}/registrations").status_code == 201

        resp_already = anna.post(f"/api/events/{event.id}/registrations")
        assert resp_already.status_code == 409

        resp_no_seats = boris.post(f"/api/events/{event.id}/registrations")
        assert resp_no_seats.status_code == 409

    reasons = [getattr(r, "reason", None) for r in caplog.records if getattr(r, "action", None) == "register_rejected"]
    assert "already_registered" in reasons
    assert "no_seats" in reasons


def test_failed_login_logs_warning_with_email(client_for, caplog):
    """Неудачный вход логируется как WARNING с полем email"""
    test_email = "intruder@test.local"
    client = client_for()

    with caplog.at_level(logging.WARNING, logger="app.auth"):
        response = client.post(
            "/api/auth/login",
            json={"email": test_email, "password": "wrong-password-value"},
        )
        assert response.status_code == 401

    login_record = next(
        (r for r in caplog.records if getattr(r, "action", None) == "login_failed"),
        None,
    )
    assert login_record is not None
    assert login_record.levelno == logging.WARNING
    assert getattr(login_record, "email", None) == test_email


def test_unhandled_exception_returns_500_and_logs_error_with_traceback(caplog):
    """Необработанное исключение: статус 500 без трассировки клиенту, в лог — ERROR с request_id и traceback"""

    @app.get("/api/test-unhandled-crash")
    def crash_route():
        raise RuntimeError("Тестовый неожиданный сбой базы данных")

    unhandled_client = TestClient(app, raise_server_exceptions=False, base_url="https://testserver")

    with caplog.at_level(logging.ERROR, logger="app.errors"):
        response = unhandled_client.get(
            "/api/test-unhandled-crash",
            headers={"x-request-id": "crash-req-777"},
        )
        assert response.status_code == 500
        assert response.json() == {"detail": "Внутренняя ошибка сервера"}
        assert "RuntimeError" not in response.text

    error_record = next(
        (r for r in caplog.records if "crash_route" in str(r.getMessage()) or "Тестовый" in str(r.getMessage())),
        None,
    )
    assert error_record is not None
    assert error_record.levelno == logging.ERROR
    assert getattr(error_record, "request_id", None) == "crash-req-777"
    assert error_record.exc_info is not None


def test_json_logging_format(capsys):
    """При LOG_FORMAT=json каждая строка вывода — корректный JSON с полями level, request_id, message"""
    from app.logs import setup_logging, request_id_var

    test_settings = Settings(log_format="json", log_level="INFO")
    setup_logging(test_settings)

    token = request_id_var.set("json-req-1234")
    try:
        custom_logger = logging.getLogger("test.json.format")
        custom_logger.info("Проверка структуры JSON логов")
    finally:
        request_id_var.reset(token)

    captured = capsys.readouterr()
    output = captured.out.strip() or captured.err.strip()
    data = json.loads(output)

    assert "level" in data
    assert data["level"] == "INFO"
    assert "request_id" in data
    assert data["request_id"] == "json-req-1234"
    assert "message" in data
    assert data["message"] == "Проверка структуры JSON логов"
