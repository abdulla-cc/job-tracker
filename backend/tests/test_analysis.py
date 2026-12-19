"""Stored AI analysis on applications: POST /applications/{id}/analysis."""
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from database import get_session
from main import app

JD = "Python developer with FastAPI and SQL experience for backend work."
RESULT = {
    "requirements": ["Python"], "nice_to_haves": ["Docker"],
    "fit_score": 81, "fit_reasoning": "Strong match.", "emphasize": ["FastAPI"],
}
CV = {"full_name": "T", "email": "t@example.com", "education": [], "skills": ["Python"], "experience": [], "projects": []}


@pytest.fixture()
def client():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        app.dependency_overrides[get_session] = lambda: session
        with TestClient(app) as c:
            yield c
    app.dependency_overrides.clear()


def signup(client):
    email = f"u{uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": "testpass123"})
    token = client.post("/auth/login", data={"username": email, "password": "testpass123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_app(client, h, jd=JD):
    return client.post("/applications", json={"company": "Acme", "role": "Dev", "job_description": jd}, headers=h).json()["id"]


def test_analysis_is_stored_and_returned_with_the_application(client):
    h = signup(client)
    client.post("/cv", json=CV, headers=h)
    app_id = make_app(client, h)
    with patch("ai_service.analyze", return_value=RESULT) as mock:
        r = client.post(f"/applications/{app_id}/analysis", headers=h)
        assert r.status_code == 200
        assert r.json()["analysis"]["fit_score"] == 81
        assert r.json()["analyzed_at"]
        mock.assert_called_once()
    # reading it back costs no AI call
    with patch("ai_service.analyze") as mock:
        got = client.get(f"/applications/{app_id}", headers=h).json()
        assert got["analysis"]["fit_score"] == 81
        mock.assert_not_called()
    assert client.get("/applications", headers=h).json()[0]["analysis"]["fit_score"] == 81


def test_new_application_has_no_analysis(client):
    h = signup(client)
    got = client.get(f"/applications/{make_app(client, h)}", headers=h).json()
    assert got["analysis"] is None and got["analyzed_at"] is None


def test_requires_a_job_description(client):
    h = signup(client)
    client.post("/cv", json=CV, headers=h)
    app_id = make_app(client, h, jd=None)
    with patch("ai_service.analyze") as mock:
        assert client.post(f"/applications/{app_id}/analysis", headers=h).status_code == 422
        mock.assert_not_called()


def test_requires_a_saved_cv(client):
    h = signup(client)
    app_id = make_app(client, h)
    assert client.post(f"/applications/{app_id}/analysis", headers=h).status_code == 400


def test_ai_failure_returns_503_and_stores_nothing(client):
    h = signup(client)
    client.post("/cv", json=CV, headers=h)
    app_id = make_app(client, h)
    with patch("ai_service.analyze", return_value={"error": "groq_api_error"}):
        assert client.post(f"/applications/{app_id}/analysis", headers=h).status_code == 503
    assert client.get(f"/applications/{app_id}", headers=h).json()["analysis"] is None


def test_editing_the_description_clears_the_stale_analysis(client):
    h = signup(client)
    client.post("/cv", json=CV, headers=h)
    app_id = make_app(client, h)
    with patch("ai_service.analyze", return_value=RESULT):
        client.post(f"/applications/{app_id}/analysis", headers=h)
    # editing other fields keeps it
    r = client.patch(f"/applications/{app_id}", json={"notes": "called them"}, headers=h)
    assert r.json()["analysis"] is not None
    # same text re-sent keeps it
    r = client.patch(f"/applications/{app_id}", json={"job_description": JD}, headers=h)
    assert r.json()["analysis"] is not None
    # changed text clears it
    r = client.patch(f"/applications/{app_id}", json={"job_description": JD + " Also Rust."}, headers=h)
    assert r.json()["analysis"] is None and r.json()["analyzed_at"] is None


def test_cannot_analyze_someone_elses_application(client):
    owner, other = signup(client), signup(client)
    client.post("/cv", json=CV, headers=other)
    app_id = make_app(client, owner)
    with patch("ai_service.analyze") as mock:
        assert client.post(f"/applications/{app_id}/analysis", headers=other).status_code == 404
        mock.assert_not_called()


def test_requires_auth(client):
    assert client.post("/applications/1/analysis").status_code == 401
