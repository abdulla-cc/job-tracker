"""Session cookie, CSRF header, and logout revocation."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

import auth_utils
from database import get_session
from main import app
from models import User

CREDS = {"email": "cookie@test.com", "password": "testpass123"}
CSRF = {"X-Requested-With": "fetch"}


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_session] = lambda: db
    # https base URL, so the client sends Secure cookies back like a real browser would
    with TestClient(app, base_url="https://testserver") as test_client:
        test_client.post("/auth/register", json=CREDS)
        yield test_client
    app.dependency_overrides.clear()


def login(client):
    return client.post("/auth/login", data={"username": CREDS["email"], "password": CREDS["password"]})


def test_login_sets_an_httponly_secure_samesite_cookie(client):
    response = login(client)
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("access_token=")
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert "max-age=" in cookie
    assert response.json()["access_token"]  # still in the body for API clients and Swagger


def test_cookie_alone_authenticates_reads(client):
    login(client)
    assert client.get("/auth/me").json()["email"] == CREDS["email"]
    assert client.get("/applications").status_code == 200


def test_cookie_writes_need_the_csrf_header(client):
    login(client)
    body = {"company": "Acme", "role": "Dev"}
    assert client.post("/applications", json=body).status_code == 403
    assert client.post("/applications", json=body, headers=CSRF).status_code == 201
    assert client.get("/applications").json()[0]["company"] == "Acme"  # reads never need it


def test_bearer_token_works_without_the_csrf_header(client):
    token = login(client).json()["access_token"]
    client.cookies.clear()
    response = client.post(
        "/applications", json={"company": "Acme", "role": "Dev"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 201


def test_no_credentials_is_401(client):
    client.cookies.clear()
    assert client.get("/auth/me").status_code == 401
    assert client.post("/applications", json={"company": "A", "role": "B"}, headers=CSRF).status_code == 401


def test_bad_cookie_is_401(client):
    client.cookies.set("access_token", "not-a-jwt")
    assert client.get("/auth/me").status_code == 401


def test_expired_cookie_is_401(client, db):
    user = db.query(User).first()
    expired = jwt.encode(
        {"sub": str(user.id), "tv": 0, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        auth_utils.JWT_SECRET, algorithm=auth_utils.JWT_ALGORITHM,
    )
    client.cookies.set("access_token", expired)
    assert client.get("/auth/me").status_code == 401


def test_logout_clears_the_cookie_and_revokes_the_token(client):
    token = login(client).json()["access_token"]
    response = client.post("/auth/logout", headers=CSRF)
    assert response.status_code == 204
    assert 'access_token=""' in response.headers["set-cookie"] or "max-age=0" in response.headers["set-cookie"].lower()
    assert client.get("/auth/me").status_code == 401  # cookie gone
    # The token itself is dead too, even for someone who copied it earlier
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    # Logging in again works and issues a fresh, valid token
    assert login(client).status_code == 200
    assert client.get("/auth/me").status_code == 200


def test_logout_without_a_session_still_succeeds(client):
    client.cookies.clear()
    assert client.post("/auth/logout", headers=CSRF).status_code == 204


def test_logout_without_csrf_header_cannot_revoke_a_cookie_session(client):
    login(client)
    assert client.post("/auth/logout").status_code == 403
    assert client.get("/auth/me").status_code == 200  # still signed in


def test_tokens_from_before_versioning_still_work(client, db):
    user = db.query(User).first()
    legacy = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        auth_utils.JWT_SECRET, algorithm=auth_utils.JWT_ALGORITHM,
    )
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {legacy}"}).status_code == 200


def test_short_jwt_secret_is_refused():
    import importlib
    import os
    import sys

    original = os.environ["JWT_SECRET"]
    os.environ["JWT_SECRET"] = "too-short"
    try:
        sys.modules.pop("auth_utils", None)
        with pytest.raises(RuntimeError, match="at least 32"):
            importlib.import_module("auth_utils")
    finally:
        os.environ["JWT_SECRET"] = original
        sys.modules.pop("auth_utils", None)
        sys.modules["auth_utils"] = auth_utils  # restore the module the app already imported
