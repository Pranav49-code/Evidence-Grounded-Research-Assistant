import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import FRONTEND_ORIGIN
from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def profile_client(tmp_path):
    db_file = tmp_path / "test_profile.db"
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
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!"):
    reg = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return reg.json()


def test_authenticated_user_can_retrieve_profile(profile_client):
    _register_and_login(profile_client, "Ada Lovelace", "ada@example.com")
    resp = profile_client.get("/api/auth/me")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Ada Lovelace"
    assert data["email"] == "ada@example.com"
    assert "password_hash" not in data


def test_authenticated_user_can_update_own_name(profile_client):
    _register_and_login(profile_client, "Ada Lovelace", "ada@example.com")
    resp = profile_client.patch(
        "/api/auth/me",
        json={"name": "  Ada King  "},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Ada King"
    assert data["email"] == "ada@example.com"

    me_resp = profile_client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Ada King"


def test_unauthenticated_profile_update_returns_401(profile_client):
    resp = profile_client.patch(
        "/api/auth/me",
        json={"name": "New Name"},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 401


def test_invalid_or_empty_names_rejected(profile_client):
    _register_and_login(profile_client, "Ada Lovelace", "ada@example.com")
    for bad_name in ["", "   ", "A", "x" * 101]:
        resp = profile_client.patch(
            "/api/auth/me",
            json={"name": bad_name},
            headers={"Origin": FRONTEND_ORIGIN},
        )
        assert resp.status_code == 422


def test_email_cannot_be_modified_via_profile_update(profile_client):
    _register_and_login(profile_client, "Ada Lovelace", "ada@example.com")
    resp = profile_client.patch(
        "/api/auth/me",
        json={"name": "Ada Updated", "email": "hacked@example.com"},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "ada@example.com"


def test_user_cannot_update_another_users_profile(tmp_path):
    db_file = tmp_path / "test_profile_two_users.db"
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
    try:
        with TestClient(app) as client_a, TestClient(app) as client_b:
            _register_and_login(client_a, "User A", "a@example.com")
            user_b = _register_and_login(client_b, "User B", "b@example.com")

            resp = client_a.patch(
                "/api/auth/me",
                json={"name": "User A Renamed", "id": user_b["id"], "user_id": user_b["id"]},
                headers={"Origin": FRONTEND_ORIGIN},
            )
            assert resp.status_code == 200
            assert resp.json()["email"] == "a@example.com"
            assert client_b.get("/api/auth/me").json()["name"] == "User B"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
