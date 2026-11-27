from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.security import hash_session_token
from app.core.config import FRONTEND_ORIGIN, SESSION_COOKIE_NAME
from app.db.database import Base, get_db
from app.db.models import User, UserSession
from app.main import app


@pytest.fixture()
def auth_client(tmp_path):
    db_file = tmp_path / "test_auth.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()


def test_registration_success(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "Ada@Example.com",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Ada Lovelace"
    assert data["email"] == "ada@example.com"
    assert "id" in data
    assert "password" not in data
    assert "password_hash" not in data


def test_duplicate_email_rejection(auth_client):
    client, _ = auth_client
    payload = {
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "password": "StrongPassword123!",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Two",
            "email": "  ADA@example.com ",
            "password": "AnotherPassword123!",
        },
    )
    assert second.status_code == 409


def test_password_hashing_uses_argon2id(auth_client):
    client, SessionLocal = auth_client
    raw_password = "StrongPassword123!"
    resp = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": raw_password,
        },
    )
    assert resp.status_code == 201

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "ada@example.com").first()
        assert user is not None
        assert user.password_hash != raw_password
        assert user.password_hash.startswith("$argon2id$")


def test_login_success_sets_httponly_cookie_and_hashes_token(auth_client):
    client, SessionLocal = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )

    resp = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "StrongPassword123!"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "ada@example.com"
    assert "token" not in data
    assert "session" not in data

    raw_cookie = resp.cookies.get(SESSION_COOKIE_NAME)
    assert raw_cookie

    set_cookie_header = resp.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie_header
    assert "samesite=lax" in set_cookie_header

    with SessionLocal() as db:
        session = db.query(UserSession).first()
        assert session is not None
        assert session.token_hash != raw_cookie
        assert session.token_hash == hash_session_token(raw_cookie)


def test_login_incorrect_password_rejection(auth_client):
    client, _ = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "WrongPassword!"},
    )
    bad_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "StrongPassword123!"},
    )
    assert bad_pw.status_code == 401
    assert bad_email.status_code == 401
    assert bad_pw.json()["detail"] == bad_email.json()["detail"]


def test_session_persistence_and_me_validation(auth_client):
    client, _ = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["name"] == "Ada Lovelace"
    assert me_data["email"] == "ada@example.com"


def test_expired_session_rejection(auth_client):
    client, SessionLocal = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )
    client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "StrongPassword123!"},
    )

    with SessionLocal() as db:
        session = db.query(UserSession).first()
        session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 401


def test_logout_and_revocation(auth_client):
    client, SessionLocal = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )
    client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "StrongPassword123!"},
    )

    logout_resp = client.post(
        "/api/auth/logout",
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert logout_resp.status_code == 200

    with SessionLocal() as db:
        session = db.query(UserSession).first()
        assert session.revoked_at is not None

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 401


def test_unauthenticated_access_rejection(auth_client):
    client, _ = auth_client
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_csrf_origin_validation_on_logout(auth_client):
    client, _ = auth_client
    client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "StrongPassword123!",
        },
    )
    client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "StrongPassword123!"},
    )

    missing_origin = client.post("/api/auth/logout")
    assert missing_origin.status_code == 403

    wrong_origin = client.post(
        "/api/auth/logout",
        headers={"Origin": "https://evil.example.com"},
    )
    assert wrong_origin.status_code == 403

    valid_origin = client.post(
        "/api/auth/logout",
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert valid_origin.status_code == 200
