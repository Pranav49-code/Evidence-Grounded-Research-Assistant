import json

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.core.document_registry import LEGACY_PRODUCTION_POINT_COUNT, legacy_document_id
from app.generation import rag_pipeline as rag_module
from app.main import app


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    root = tmp_path / "documents"
    monkeypatch.setattr(routes, "DATA_ROOT", root)
    monkeypatch.setattr(routes, "UPLOAD_DIR", root / "uploads")
    monkeypatch.setattr(routes, "REGISTRY_PATH", root / "registry.json")
    with TestClient(app) as client:
        yield client


def write_registry(path, *records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({record["document_id"]: record for record in records}), encoding="utf-8")


def ready_record(document_id, **overrides):
    record = {
        "document_id": document_id,
        "original_filename": f"{document_id}.pdf",
        "stored_filename": f"{document_id}.pdf",
        "file_size": 123,
        "status": "ready",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
        "chunk_count": 3,
        "metadata": {},
        "filename": f"{document_id}.pdf",
        "size_bytes": 123,
    }
    record.update(overrides)
    return record


class FakePipeline:
    def __init__(self):
        self.calls = []
        self.closed = False

    def ask(self, question, document_ids=None):
        self.calls.append((question, document_ids))
        evidence = [{
            "chunk_id": "chunk-a",
            "document_id": "doc-a",
            "source": "paper.pdf",
            "page_number": 2,
            "chunk_index": 1,
            "text": "evidence",
            "metadata": {"title": "Paper"},
            "rerank_score": 0.8,
        }]
        return {
            "question": question,
            "answer": "Answer",
            "generated_answer": "Generated",
            "status": "VERIFIED",
            "retrieved_chunks": evidence,
            "verification_results": [{
                "claim": "claim",
                "verdict": "SUPPORTED",
                "evidence": [{
                    "chunk_id": "chunk-a", "document_id": "doc-a",
                    "source": "paper.pdf", "page_number": 2,
                }],
            }],
            "claims": ["claim"],
            "abstention": {"abstain": False, "reason": "verified"},
        }

    def close(self):
        self.closed = True


def install_fake_pipeline(monkeypatch):
    fake = FakePipeline()
    constructions = []

    def factory():
        constructions.append(True)
        return fake

    monkeypatch.setattr(rag_module, "RAGPipeline", factory)
    return fake, constructions


def test_question_only_request_remains_valid_and_response_carries_document_ids(api_client, monkeypatch):
    fake, _ = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "What does the paper say?"})

    assert response.status_code == 200
    assert fake.calls == [("What does the paper say?", None)]
    body = response.json()
    assert body["retrieved_evidence"][0]["document_id"] == "doc-a"
    assert body["citations"][0]["document_id"] == "doc-a"
    assert fake.closed


@pytest.mark.parametrize("document_ids", [["doc-a"], ["doc-a", "doc-b"]])
def test_ready_single_and_multiple_documents_reach_rag(api_client, monkeypatch, document_ids):
    write_registry(routes.REGISTRY_PATH, *(ready_record(document_id) for document_id in document_ids))
    fake, constructions = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "Question?", "document_ids": document_ids})

    assert response.status_code == 200
    assert constructions == [True]
    assert fake.calls == [("Question?", document_ids)]


def test_unknown_document_is_rejected_before_rag_initialization(api_client, monkeypatch):
    fake, constructions = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "Question?", "document_ids": ["missing"]})

    assert response.status_code == 422
    assert "Unknown document_id" in response.json()["detail"]
    assert constructions == []
    assert fake.calls == []


@pytest.mark.parametrize("status", ["ingesting", "failed", "failed_cleanup_required"])
def test_non_ready_document_is_rejected_before_rag_initialization(api_client, monkeypatch, status):
    write_registry(routes.REGISTRY_PATH, ready_record("doc-a", status=status))
    fake, constructions = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "Question?", "document_ids": ["doc-a"]})

    assert response.status_code == 422
    assert "not ready" in response.json()["detail"]
    assert constructions == []
    assert fake.calls == []


def test_incomplete_ready_document_is_rejected_before_rag_initialization(api_client, monkeypatch):
    incomplete = ready_record("doc-a")
    del incomplete["chunk_count"]
    write_registry(routes.REGISTRY_PATH, incomplete)
    fake, constructions = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "Question?", "document_ids": ["doc-a"]})

    assert response.status_code == 422
    assert "incomplete registry metadata" in response.json()["detail"]
    assert constructions == []
    assert fake.calls == []


def test_empty_explicit_selection_is_rejected_before_rag_initialization(api_client, monkeypatch):
    fake, constructions = install_fake_pipeline(monkeypatch)

    response = api_client.post("/api/ask", json={"question": "Question?", "document_ids": []})

    assert response.status_code == 422
    assert "must not be empty" in response.json()["detail"]
    assert constructions == []
    assert fake.calls == []


def test_legacy_selection_returns_actionable_conflict_before_rag_initialization(api_client, monkeypatch):
    fake, constructions = install_fake_pipeline(monkeypatch)
    monkeypatch.setattr(routes, "_legacy_document_filter_ready", lambda: False)

    response = api_client.post(
        "/api/ask",
        json={"question": "Question?", "document_ids": [legacy_document_id()]},
    )

    assert response.status_code == 409
    assert "payload migration" in response.json()["detail"]
    assert "No answer was generated" in response.json()["detail"]
    assert constructions == []
    assert fake.calls == []


def test_migrated_legacy_selection_is_allowed_and_registry_is_bootstrapped(api_client, monkeypatch):
    legacy_id = legacy_document_id()
    fake, constructions = install_fake_pipeline(monkeypatch)
    monkeypatch.setattr(routes, "_legacy_document_filter_ready", lambda: True)

    response = api_client.post(
        "/api/ask",
        json={"question": "Question?", "document_ids": [legacy_id]},
    )

    assert response.status_code == 200
    assert constructions == [True]
    assert fake.calls == [("Question?", [legacy_id])]
    record = routes._read_registry()[legacy_id]
    assert record["status"] == "ready"
    assert record["chunk_count"] == LEGACY_PRODUCTION_POINT_COUNT
