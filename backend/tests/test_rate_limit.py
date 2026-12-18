"""Rate limits on login, registration and the AI endpoints."""
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from database import get_session
from main import app
from rate_limit import limiter

JD = {"job_description": "Python developer with FastAPI and SQL experience for backend work."}
CV = {
    "full_name": "Test User", "email": "t@example.com", "phone": None,
    "education": '[{"school": "Uni", "degree": "BSc", "dates": "2020"}]',
    "skills": '["Python"]',
    "experience": '[{"title": "Dev", "company": "Co", "bullets": ["x"]}]',
    "projects": '[{"name": "P", "description": "d", "bullets": ["y"]}]',
}


@pytest.fixture()
def client():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        app.dependency_overrides[get_session] = lambda: session
        with TestClient(app) as test_client:
            yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def limits_on():
    limiter.reset()
    limiter.enabled = True
    yield


def register_and_login(client):
    email = f"u_{uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": "testpass123"})
    token = client.post("/auth/login", data={"username": email, "password": "testpass123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_login_is_limited_per_ip(client, limits_on):
    bad = {"username": "nobody@test.com", "password": "wrong-password"}
    codes = [client.post("/auth/login", data=bad).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
    last = client.post("/auth/login", data=bad)
    assert last.json() == {"detail": "Too many requests. Please wait a moment and try again."}
    assert int(last.headers["Retry-After"]) > 0


def test_register_is_limited_per_ip(client, limits_on):
    codes = [
        client.post("/auth/register", json={"email": f"r{i}@test.com", "password": "testpass123"}).status_code
        for i in range(11)
    ]
    assert codes[:10] == [201] * 10
    assert codes[10] == 429


def _ok_groq():
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = (
        '{"requirements": ["Python"], "nice_to_haves": [], "fit_score": 70,'
        ' "fit_reasoning": "ok", "emphasize": []}'
    )
    return response


@patch("ai_service.client")
def test_ai_is_limited_per_account_not_per_ip(mock_client, client, limits_on):
    mock_client.chat.completions.create.return_value = _ok_groq()
    # Two accounts from the same address: each has its own budget
    limiter.enabled = False
    alice, bob = register_and_login(client), register_and_login(client)
    for headers in (alice, bob):
        assert client.post("/cv", json=CV, headers=headers).status_code == 201
    limiter.enabled = True

    alice_codes = [client.post("/analyze", json=JD, headers=alice).status_code for _ in range(11)]
    assert alice_codes[:10] == [200] * 10
    assert alice_codes[10] == 429
    # Alice's budget is spent, Bob's is untouched
    assert client.post("/analyze", json=JD, headers=bob).status_code == 200
    # A 429 never reaches the model
    assert mock_client.chat.completions.create.call_count == 11


def test_normal_routes_are_not_limited(client, limits_on):
    limiter.enabled = False
    headers = register_and_login(client)
    limiter.enabled = True
    codes = {client.get("/applications", headers=headers).status_code for _ in range(30)}
    assert codes == {200}
