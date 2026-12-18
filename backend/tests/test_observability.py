"""/health database check, request IDs, structured logs and the 500 handler."""
import json
import logging

import pytest
from fastapi.testclient import TestClient

import main
import observability
from main import app


@pytest.fixture()
def client():
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_health_reports_database_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_is_503_when_database_is_down(client, monkeypatch):
    def broken_connect():
        raise ConnectionError("database paused")

    monkeypatch.setattr(main.engine, "connect", broken_connect)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}


def test_request_id_is_generated_and_returned(client):
    first = client.get("/health").headers["X-Request-ID"]
    second = client.get("/health").headers["X-Request-ID"]
    assert len(first) == 32 and first != second


def test_safe_incoming_request_id_is_kept_unsafe_one_replaced(client):
    assert client.get("/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"
    unsafe = client.get("/health", headers={"X-Request-ID": "x\" injected"}).headers["X-Request-ID"]
    assert unsafe != "x\" injected" and len(unsafe) == 32


def test_request_is_logged_as_json_with_its_id(client, caplog):
    caplog.set_level(logging.INFO, logger="app")
    response = client.get("/applications")  # 401 without a token; still logged
    record = next(r for r in caplog.records if r.getMessage() == "request")
    line = json.loads(observability.JsonFormatter().format(record))
    assert line["path"] == "/applications"
    assert line["status"] == 401
    assert line["request_id"] == response.headers["X-Request-ID"]
    assert "duration_ms" in line


def test_unhandled_error_returns_500_with_reference_and_logs_traceback(client, caplog):
    @app.get("/_boom")
    def boom():
        raise RuntimeError("kaboom")

    try:
        caplog.set_level(logging.ERROR, logger="app")
        response = client.get("/_boom")
        request_id = response.headers["X-Request-ID"]
        assert response.status_code == 500
        assert response.json() == {"detail": f"Something went wrong on our side. Reference: {request_id}"}
        assert "kaboom" not in response.text  # internals never reach the client
        logged = next(r for r in caplog.records if r.getMessage() == "unhandled error")
        assert logged.exc_info and "kaboom" in str(logged.exc_info[1])
    finally:
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != "/_boom"]
