import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.auth.routes as auth_routes
import app.db.database as db_module
from app.core.config import FRONTEND_ORIGIN
from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def extended_profile_client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_profile_ext.db"
    photos_dir = tmp_path / "profile_photos"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    monkeypatch.setattr(auth_routes, "_get_profile_photos_dir", lambda: photos_dir)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, photos_dir
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!"):
    reg = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return reg.json()


def test_schema_migration_preserves_existing_users(tmp_path, monkeypatch):
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        """
        CREATE TABLE users (
            id VARCHAR(36) PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            email VARCHAR(320) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            created_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        ("u1", "Legacy User", "legacy@example.com", "hash", "2026-01-01T00:00:00Z"),
    )
    conn.commit()
    conn.close()

    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(db_module, "engine", engine)
    db_module._ensure_user_profile_columns()

    conn = sqlite3.connect(db_file)
    row = conn.execute("SELECT id, name, email, age, pronouns, institute, position, profile_photo_filename FROM users WHERE id='u1'").fetchone()
    conn.close()
    engine.dispose()

    assert row == ("u1", "Legacy User", "legacy@example.com", None, None, None, None, None)


def test_update_optional_profile_fields_and_email_immutable(extended_profile_client):
    client, _ = extended_profile_client
    _register_and_login(client, "Grace Hopper", "grace@example.com")

    resp = client.patch(
        "/api/auth/me",
        json={
            "name": "Rear Admiral Grace Hopper",
            "email": "hacked@example.com",
            "age": 45,
            "pronouns": "She/Her",
            "institute": "Yale University",
            "position": "Professor",
        },
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Rear Admiral Grace Hopper"
    assert data["email"] == "grace@example.com"
    assert data["age"] == 45
    assert data["pronouns"] == "She/Her"
    assert data["institute"] == "Yale University"
    assert data["position"] == "Professor"


def test_unauthenticated_profile_update_rejected(extended_profile_client):
    client, _ = extended_profile_client
    resp = client.patch(
        "/api/auth/me",
        json={"name": "Anon"},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 401


def test_user_cannot_update_another_users_profile(extended_profile_client):
    client, _ = extended_profile_client
    _register_and_login(client, "User A", "a@example.com")
    client.post("/api/auth/logout", headers={"Origin": FRONTEND_ORIGIN})

    _register_and_login(client, "User B", "b@example.com")
    resp = client.patch(
        "/api/auth/me",
        json={"name": "User B Updated", "institute": "MIT"},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "b@example.com"

    client.post("/api/auth/logout", headers={"Origin": FRONTEND_ORIGIN})
    client.post("/api/auth/login", json={"email": "a@example.com", "password": "StrongPass123!"})
    me_a = client.get("/api/auth/me").json()
    assert me_a["name"] == "User A"
    assert me_a["institute"] is None


def test_profile_photo_upload_fetch_and_delete(extended_profile_client):
    client, _ = extended_profile_client
    _register_and_login(client, "Photo User", "photo@example.com")

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    upload = client.post(
        "/api/auth/me/photo",
        files={"file": ("avatar.png", png_bytes, "image/png")},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert upload.status_code == 200
    assert upload.json()["profile_photo_url"].startswith("/api/auth/me/photo")

    fetched = client.get("/api/auth/me/photo")
    assert fetched.status_code == 200
    assert fetched.content == png_bytes

    # Another user cannot access Photo User's photo
    client.post("/api/auth/logout", headers={"Origin": FRONTEND_ORIGIN})
    _register_and_login(client, "Other User", "other@example.com")
    other_fetch = client.get("/api/auth/me/photo")
    assert other_fetch.status_code == 404

    # Log back in as Photo User and delete photo
    client.post("/api/auth/logout", headers={"Origin": FRONTEND_ORIGIN})
    client.post("/api/auth/login", json={"email": "photo@example.com", "password": "StrongPass123!"})
    deleted = client.delete("/api/auth/me/photo", headers={"Origin": FRONTEND_ORIGIN})
    assert deleted.status_code == 200
    assert deleted.json()["profile_photo_url"] is None
    assert client.get("/api/auth/me/photo").status_code == 404


def test_profile_photo_rejects_invalid_and_oversized_files(extended_profile_client):
    client, _ = extended_profile_client
    _register_and_login(client, "Validator", "val@example.com")

    bad_type = client.post(
        "/api/auth/me/photo",
        files={"file": ("script.txt", b"not an image", "text/plain")},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert bad_type.status_code == 400

    oversized = client.post(
        "/api/auth/me/photo",
        files={"file": ("huge.png", b"\x89PNG\r\n\x1a\n" + b"a" * (5 * 1024 * 1024 + 10), "image/png")},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert oversized.status_code == 413
