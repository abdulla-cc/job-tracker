"""The "Try the demo" accounts."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from database import get_session
from main import app
from models import Application, BaseCV, User
from rate_limit import limiter
from services.demo import purge_expired_demos


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_session] = lambda: db
    with TestClient(app, base_url="https://testserver") as c:
        yield c
    app.dependency_overrides.clear()


def test_demo_signs_in_with_a_prefilled_account(client):
    r = client.post("/auth/demo")
    assert r.status_code == 201
    assert "access_token" in r.cookies  # httpOnly session cookie
    me = client.get("/auth/me").json()
    assert me["is_demo"] is True
    apps = client.get("/applications").json()
    assert len(apps) == 6
    assert {a["status"] for a in apps} == {"applied", "interviewing", "offer", "rejected"}
    assert any(a["analysis"] for a in apps)
    assert client.get("/cv").status_code == 200


def test_each_click_gets_a_separate_account(client):
    client.post("/auth/demo")
    first = client.get("/auth/me").json()["id"]
    client.post("/auth/demo")
    assert client.get("/auth/me").json()["id"] != first


def test_demo_users_can_edit_their_board(client):
    client.post("/auth/demo")
    app_id = client.get("/applications").json()[0]["id"]
    r = client.patch(f"/applications/{app_id}", json={"status": "offer"}, headers={"X-Requested-With": "fetch"})
    assert r.status_code == 200 and r.json()["status"] == "offer"


def test_demo_users_cannot_spend_ai_quota(client):
    client.post("/auth/demo")
    h = {"X-Requested-With": "fetch"}
    app_id = client.get("/applications").json()[0]["id"]
    with patch("ai_service.analyze") as analyze, patch("ai_service.tailor_cv") as tailor:
        assert client.post(f"/applications/{app_id}/analysis", headers=h).status_code == 403
        jd = {"job_description": "Python developer with FastAPI and SQL experience."}
        assert client.post("/analyze", json=jd, headers=h).status_code == 403
        assert client.post("/tailor-cv", json=jd, headers=h).status_code == 403
        analyze.assert_not_called()
        tailor.assert_not_called()


def test_real_users_are_not_demo(client):
    client.post("/auth/register", json={"email": "real@example.com", "password": "testpass123"})
    client.post("/auth/login", data={"username": "real@example.com", "password": "testpass123"})
    assert client.get("/auth/me").json()["is_demo"] is False


def test_expired_demo_accounts_are_deleted_with_their_data_but_real_users_stay(client, db):
    client.post("/auth/demo")
    client.post("/auth/logout", headers={"X-Requested-With": "fetch"})
    client.post("/auth/register", json={"email": "real@example.com", "password": "testpass123"})
    demo = db.exec(select(User).where(User.is_demo == True)).one()  # noqa: E712
    demo.created_at = datetime.now(timezone.utc) - timedelta(hours=25)
    real = db.exec(select(User).where(User.email == "real@example.com")).one()
    real.created_at = datetime.now(timezone.utc) - timedelta(days=90)
    db.add(demo); db.add(real); db.commit()

    assert purge_expired_demos(db) == 1
    assert db.exec(select(User).where(User.is_demo == True)).all() == []  # noqa: E712
    assert db.exec(select(Application)).all() == [] and db.exec(select(BaseCV)).all() == []
    assert db.exec(select(User).where(User.email == "real@example.com")).first() is not None


def test_demo_creation_is_rate_limited(client):
    limiter.reset(); limiter.enabled = True
    try:
        codes = [client.post("/auth/demo").status_code for _ in range(11)]
    finally:
        limiter.enabled = False; limiter.reset()
    assert codes[:10] == [201] * 10 and codes[10] == 429
