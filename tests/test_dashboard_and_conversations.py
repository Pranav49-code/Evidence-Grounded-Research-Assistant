import json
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
def isolated_conv_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_conv.db"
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

    class FakePipeline:
        def ask(self, question: str, document_ids=None):
            if "unknown" in question.lower():
                return {
                    "question": question,
                    "answer": "Insufficient evidence.",
                    "generated_answer": "",
                    "status": "INSUFFICIENT_EVIDENCE",
                    "retrieved_chunks": [],
                    "claims": [],
                    "verification_results": [],
                    "abstention": {"abstained": True, "reason": "No evidence"},
                }
            return {
                "question": question,
                "answer": "Verified answer.",
                "generated_answer": "Verified answer.",
                "status": "VERIFIED",
                "retrieved_chunks": [
                    {
                        "chunk_id": "c1",
                        "document_id": document_ids[0] if document_ids else "d1",
                        "source": "paper.pdf",
                        "page_number": 1,
                        "text": "Sample evidence",
                        "rerank_score": 0.9,
                    }
                ],
                "claims": ["Claim 1"],
                "verification_results": [{"claim": "Claim 1", "evidence": [{"chunk_id": "c1"}]}],
                "abstention": {"abstained": False},
            }

        def close(self):
            pass

    monkeypatch.setattr(rag_module, "RAGPipeline", FakePipeline)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, data_root, registry_path
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> str:
    reg = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return reg.json()["id"]


def _seed_ready_doc(registry_path, doc_id: str, owner_id: str):
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {}
    registry[doc_id] = {
        "document_id": doc_id,
        "original_filename": f"{doc_id}.pdf",
        "stored_filename": f"{doc_id}.pdf",
        "file_size": 100,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "status": "ready",
        "chunk_count": 2,
        "owner_id": owner_id,
    }
    registry_path.write_text(json.dumps(registry), encoding="utf-8")


def test_dashboard_stats_empty_and_isolated(isolated_conv_env):
    client, _, registry_path = isolated_conv_env
    user_a = _register_and_login(client, "User A", "a@example.com")

    empty_stats = client.get("/api/dashboard/stats")
    assert empty_stats.status_code == 200
    assert empty_stats.json() == {
        "total_documents": 0,
        "research_queries": 0,
        "verified_answers": 0,
        "abstained_answers": 0,
    }

    _seed_ready_doc(registry_path, "doc-a", user_a)
    conv = client.post("/api/conversations", json={"title": "Research A"}).json()
    client.post("/api/ask", json={"question": "What is X?", "conversation_id": conv["id"]})
    client.post("/api/ask", json={"question": "What is unknown?", "conversation_id": conv["id"]})

    stats_a = client.get("/api/dashboard/stats").json()
    assert stats_a == {
        "total_documents": 1,
        "research_queries": 2,
        "verified_answers": 1,
        "abstained_answers": 1,
    }

    # User B should see 0s
    client.post("/api/auth/logout")
    _register_and_login(client, "User B", "b@example.com")
    stats_b = client.get("/api/dashboard/stats").json()
    assert stats_b == {
        "total_documents": 0,
        "research_queries": 0,
        "verified_answers": 0,
        "abstained_answers": 0,
    }


def test_conversation_persistence_rename_pin_and_delete(isolated_conv_env):
    client, _, registry_path = isolated_conv_env
    user_id = _register_and_login(client, "Researcher", "res@example.com")
    _seed_ready_doc(registry_path, "doc-1", user_id)

    c1 = client.post("/api/conversations", json={"title": "First Topic"}).json()
    c2 = client.post("/api/conversations", json={"title": "Second Topic"}).json()

    ask_resp = client.post(
        "/api/ask",
        json={"question": "Explain attention", "conversation_id": c1["id"]},
    )
    assert ask_resp.status_code == 200
    assert ask_resp.json()["conversation_id"] == c1["id"]

    # Retrieve message history
    detail = client.get(f"/api/conversations/{c1['id']}").json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["role"] == "assistant"
    assert detail["messages"][1]["answer_status"] == "VERIFIED"

    # Rename c1
    renamed = client.patch(
        f"/api/conversations/{c1['id']}",
        json={"title": "Attention Mechanisms"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Attention Mechanisms"

    # Pin c1 and verify pinned appears first
    pinned = client.patch(
        f"/api/conversations/{c1['id']}",
        json={"is_pinned": True},
    )
    assert pinned.status_code == 200
    assert pinned.json()["is_pinned"] is True

    listing = client.get("/api/conversations").json()
    assert listing[0]["id"] == c1["id"]
    assert listing[1]["id"] == c2["id"]

    # Delete c2
    deleted = client.delete(f"/api/conversations/{c2['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/api/conversations/{c2['id']}").status_code == 404


def test_conversation_ownership_and_auth_enforcement(isolated_conv_env):
    client, _, _ = isolated_conv_env
    assert client.get("/api/conversations").status_code == 401
    assert client.get("/api/dashboard/stats").status_code == 401

    _register_and_login(client, "Owner", "owner@example.com")
    conv = client.post("/api/conversations", json={"title": "Private"}).json()
    client.post("/api/auth/logout")

    _register_and_login(client, "Other", "other@example.com")
    assert client.get(f"/api/conversations/{conv['id']}").status_code == 404
    assert client.patch(f"/api/conversations/{conv['id']}", json={"title": "Hacked"}).status_code == 404
    assert client.delete(f"/api/conversations/{conv['id']}").status_code == 404
    assert client.get("/api/conversations/nonexistent-id").status_code == 404
