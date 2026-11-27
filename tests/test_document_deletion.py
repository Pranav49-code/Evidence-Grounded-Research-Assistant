import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.api.routes as api_routes
from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def isolated_docs_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_delete_docs.db"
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

    data_root = tmp_path / "documents"
    data_root.mkdir(parents=True, exist_ok=True)
    registry_path = data_root / "registry.json"

    monkeypatch.setattr(api_routes, "DATA_ROOT", data_root)
    monkeypatch.setattr(api_routes, "REGISTRY_PATH", registry_path)

    deleted_vector_ids: list[str] = []

    def fake_rollback_document(document_id: str) -> None:
        deleted_vector_ids.append(document_id)

    monkeypatch.setattr(api_routes, "_rollback_document", fake_rollback_document)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, data_root, registry_path, deleted_vector_ids
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> str:
    reg = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return reg.json()["id"]


def _seed_document(data_root, registry_path, doc_id: str, owner_id: str | None, filename: str):
    pdf_path = data_root / filename
    pdf_path.write_bytes(b"%PDF-1.4\n%test\n")
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {}
    record = {
        "document_id": doc_id,
        "original_filename": filename,
        "stored_filename": filename,
        "file_size": 16,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "status": "ready",
        "chunk_count": 3,
    }
    if owner_id is not None:
        record["owner_id"] = owner_id
    registry[doc_id] = record
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    return pdf_path


def test_user_can_delete_own_document(isolated_docs_env):
    client, data_root, registry_path, deleted_vector_ids = isolated_docs_env
    user_id = _register_and_login(client, "Alice", "alice@example.com")

    pdf1 = _seed_document(data_root, registry_path, "doc-1", user_id, "doc-1.pdf")
    pdf2 = _seed_document(data_root, registry_path, "doc-2", user_id, "doc-2.pdf")

    resp = client.delete("/api/documents/doc-1")
    assert resp.status_code == 200
    assert resp.json()["document_id"] == "doc-1"

    # Registry entry removed, other document untouched
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    assert "doc-1" not in registry
    assert "doc-2" in registry

    # Associated Qdrant vectors deleted only for doc-1
    assert deleted_vector_ids == ["doc-1"]

    # Stored PDF removed, other PDF untouched
    assert not pdf1.exists()
    assert pdf2.exists()


def test_unauthenticated_deletion_returns_401(isolated_docs_env):
    client, data_root, registry_path, deleted_vector_ids = isolated_docs_env
    _seed_document(data_root, registry_path, "doc-1", "some-user", "doc-1.pdf")

    resp = client.delete("/api/documents/doc-1")
    assert resp.status_code == 401
    assert deleted_vector_ids == []


def test_cross_user_deletion_returns_404(isolated_docs_env):
    client, data_root, registry_path, deleted_vector_ids = isolated_docs_env
    owner_id = _register_and_login(client, "Owner", "owner@example.com")
    pdf = _seed_document(data_root, registry_path, "doc-owner", owner_id, "doc-owner.pdf")
    client.post("/api/auth/logout")

    _register_and_login(client, "Attacker", "attacker@example.com")
    resp = client.delete("/api/documents/doc-owner")
    assert resp.status_code == 404
    assert deleted_vector_ids == []
    assert pdf.exists()


def test_legacy_unowned_document_cannot_be_deleted(isolated_docs_env):
    client, data_root, registry_path, deleted_vector_ids = isolated_docs_env
    _register_and_login(client, "User", "user@example.com")
    pdf = _seed_document(data_root, registry_path, "doc-legacy", None, "doc-legacy.pdf")

    resp = client.delete("/api/documents/doc-legacy")
    assert resp.status_code == 404
    assert deleted_vector_ids == []
    assert pdf.exists()
