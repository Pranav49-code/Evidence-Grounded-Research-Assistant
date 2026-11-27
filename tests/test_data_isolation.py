from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.api.routes as api_routes
import app.generation.rag_pipeline as rag_module
from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_isolation.db"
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
    upload_dir = data_root / "uploads"
    registry_path = data_root / "registry.json"
    monkeypatch.setattr(api_routes, "DATA_ROOT", data_root)
    monkeypatch.setattr(api_routes, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(api_routes, "REGISTRY_PATH", registry_path)

    def fake_ingest_pdf(path, document_id, original_filename):
        return [
            {
                "chunk_id": f"{document_id}-c1",
                "document_id": document_id,
                "text": f"Content from {original_filename}",
                "metadata": {"source": original_filename},
            }
        ]

    monkeypatch.setattr(api_routes, "ingest_pdf", fake_ingest_pdf)
    monkeypatch.setattr(api_routes, "_persist_document_chunks", lambda chunks, doc_id: None)

    app.dependency_overrides[get_db] = override_get_db
    yield tmp_path
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!"):
    reg = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return reg.json()


def _upload_sample_pdf(client: TestClient, filename: str = "paper.pdf"):
    return client.post(
        "/api/documents/upload",
        files={"file": (filename, b"%PDF-1.4 sample content", "application/pdf")},
    )


def test_unauthenticated_endpoints_rejected(isolated_env):
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/documents/upload",
                files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")},
            ).status_code
            == 401
        )
        assert client.get("/api/documents").status_code == 401
        assert client.get("/api/documents/some-id").status_code == 401
        assert client.post("/api/ask", json={"question": "What is this?"}).status_code == 401


def test_user_isolation_on_documents_and_explicit_ask(isolated_env):
    with TestClient(app) as client_a, TestClient(app) as client_b:
        user_a = _register_and_login(client_a, "User A", "a@example.com")
        _register_and_login(client_b, "User B", "b@example.com")

        upload_b = _upload_sample_pdf(client_b, "secret_b.pdf")
        assert upload_b.status_code == 201
        doc_b_id = upload_b.json()["document_id"]

        # User A cannot list or fetch User B's document
        assert client_a.get("/api/documents").json() == []
        assert client_a.get(f"/api/documents/{doc_b_id}").status_code == 404

        # User A cannot query User B's document by explicit ID
        ask_resp = client_a.post(
            "/api/ask",
            json={"question": "Summarize", "document_ids": [doc_b_id]},
        )
        assert ask_resp.status_code == 422
        assert user_a["id"] != upload_b.json().get("owner_id")


def test_retrieval_isolation_and_own_document_workflow(isolated_env, monkeypatch):
    captured_calls = []

    class FakeRAGPipeline:
        def ask(self, question, document_ids=None):
            captured_calls.append((question, list(document_ids or [])))
            return {
                "question": question,
                "answer": "Grounded answer.",
                "generated_answer": "Grounded answer.",
                "status": "VERIFIED",
                "retrieved_chunks": [
                    {
                        "chunk_id": "c1",
                        "document_id": document_ids[0] if document_ids else None,
                        "source": "doc_a.pdf",
                        "page_number": 1,
                        "text": "Evidence from A",
                        "rerank_score": 0.9,
                    }
                ],
                "claims": [],
                "verification_results": [],
                "abstention": {"abstained": False},
            }

        def close(self):
            pass

    monkeypatch.setattr(rag_module, "RAGPipeline", FakeRAGPipeline)

    with TestClient(app) as client_a, TestClient(app) as client_b:
        _register_and_login(client_a, "User A", "a2@example.com")
        _register_and_login(client_b, "User B", "b2@example.com")

        doc_a = _upload_sample_pdf(client_a, "doc_a.pdf").json()
        doc_b = _upload_sample_pdf(client_b, "doc_b.pdf").json()

        list_a = client_a.get("/api/documents").json()
        assert [d["document_id"] for d in list_a] == [doc_a["document_id"]]

        detail_a = client_a.get(f"/api/documents/{doc_a['document_id']}")
        assert detail_a.status_code == 200

        ask_a = client_a.post("/api/ask", json={"question": "What does A say?"})
        assert ask_a.status_code == 200
        assert ask_a.json()["status"] == "VERIFIED"
        assert captured_calls == [("What does A say?", [doc_a["document_id"]])]
        assert doc_b["document_id"] not in captured_calls[0][1]


def test_unowned_legacy_documents_are_not_exposed(isolated_env):
    # Seed an unowned legacy record directly in registry.json
    legacy_id = "legacy-doc-123"
    api_routes._write_registry(
        {
            legacy_id: {
                "document_id": legacy_id,
                "original_filename": "legacy.pdf",
                "stored_filename": "legacy.pdf",
                "file_size": 100,
                "status": "ready",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
                "chunk_count": 5,
                "filename": "legacy.pdf",
                "size_bytes": 100,
                "metadata": {},
            }
        }
    )

    with TestClient(app) as client:
        _register_and_login(client, "User A", "legacy_check@example.com")

        assert client.get("/api/documents").json() == []
        assert client.get(f"/api/documents/{legacy_id}").status_code == 404
        assert (
            client.post(
                "/api/ask",
                json={"question": "Query legacy", "document_ids": [legacy_id]},
            ).status_code
            == 422
        )
        # Asking without document_ids when user owns 0 docs returns INSUFFICIENT_EVIDENCE
        ask_all = client.post("/api/ask", json={"question": "Query all"})
        assert ask_all.status_code == 200
        assert ask_all.json()["status"] == "INSUFFICIENT_EVIDENCE"
        assert ask_all.json()["retrieved_evidence"] == []
