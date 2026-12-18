"""CORS: only the listed sites may call the API from a browser."""
import pytest
from fastapi.testclient import TestClient

from main import DEFAULT_DEV_ORIGINS, app, parse_cors_origins


def test_parse_expands_bare_hosts_and_trims():
    assert parse_cors_origins("job-tracker-web-ckxo.onrender.com, http://localhost:5173/ ,,") == [
        "https://job-tracker-web-ckxo.onrender.com",
        "http://localhost:5173",
    ]


def test_parse_has_no_wildcards():
    assert parse_cors_origins("") == []
    assert "*" not in DEFAULT_DEV_ORIGINS


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def preflight(client, origin):
    return client.options(
        "/applications",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "authorization,content-type"},
    )


def test_listed_origin_is_allowed(client):
    response = preflight(client, "http://localhost:5173")
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in response.headers


@pytest.mark.parametrize("origin", [
    "https://someone-elses-app.onrender.com",   # used to be allowed by the *.onrender.com regex
    "https://job-tracker-web-ckxo.onrender.com.evil.com",
    "http://localhost:9999",
])
def test_other_origins_are_refused(client, origin):
    response = preflight(client, origin)
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_actual_request_from_unlisted_origin_gets_no_cors_header(client):
    response = client.get("/health", headers={"Origin": "https://someone-elses-app.onrender.com"})
    assert "access-control-allow-origin" not in response.headers


def test_response_headers_the_frontend_needs_are_exposed(client):
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    exposed = response.headers["access-control-expose-headers"]
    assert "X-Total-Count" in exposed and "X-Request-ID" in exposed
