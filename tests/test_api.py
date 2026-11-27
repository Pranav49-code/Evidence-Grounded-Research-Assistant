import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    root = tmp_path / "documents"
    monkeypatch.setattr(routes, "DATA_ROOT", root)
    monkeypatch.setattr(routes, "UPLOAD_DIR", root / "uploads")
    monkeypatch.setattr(routes, "REGISTRY_PATH", root / "registry.json")
    monkeypatch.setattr(routes, "_persist_document_chunks", lambda chunks, document_id: None)
    monkeypatch.setattr(routes, "_rollback_document", lambda document_id: None)
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_invalid_pdf_upload_rejected(client):
    response = client.post("/api/documents/upload", files={"file": ("notes.txt", b"not pdf", "text/plain")})
    assert response.status_code == 415


def test_successful_upload(client, monkeypatch):
    def fake_ingest(path):
        assert path.exists()
        assert path.name.endswith(".pdf")
        return [{"chunk_id": "chunk-1"}, {"chunk_id": "chunk-2"}]
    def checked_ingest(path, document_id, original_filename):
        assert document_id in path.name
        assert original_filename == "paper.pdf"
        return fake_ingest(path)
    monkeypatch.setattr(routes, "ingest_pdf", checked_ingest)
    response = client.post("/api/documents/upload", files={"file": ("paper.pdf", b"%PDF fake", "application/pdf")})
    assert response.status_code == 201
    record = response.json()
    assert record["filename"] == "paper.pdf"
    assert record["chunk_count"] == 2
    assert record["document_id"]
    assert record["status"] == "ready"


def test_document_listing(client, monkeypatch):
    monkeypatch.setattr(routes, "ingest_pdf", lambda path, **kwargs: [])
    uploaded = client.post("/api/documents/upload", files={"file": ("paper.pdf", b"pdf", "application/pdf")})
    assert uploaded.status_code == 201
    assert client.get("/api/documents").json() == [uploaded.json()]


def test_document_details(client, monkeypatch):
    monkeypatch.setattr(routes, "ingest_pdf", lambda path, **kwargs: [])
    uploaded = client.post("/api/documents/upload", files={"file": ("doc.pdf", b"pdf", "application/pdf")}).json()
    response = client.get(f"/api/documents/{uploaded['document_id']}")
    assert response.status_code == 200
    assert response.json() == uploaded


def test_missing_document_returns_404(client):
    assert client.get("/api/documents/missing-id").status_code == 404


def test_ask_uses_mocked_pipeline_and_returns_evidence(client, monkeypatch):
    class FakePipeline:
        closed = False
        def ask(self, question):
            return {"question": question, "answer": "Verified answer", "generated_answer": "Answer",
                    "status": "VERIFIED", "retrieved_chunks": [{"chunk_id": "c1", "text": "evidence"}],
                    "verification_results": [{"evidence": [{"chunk_id": "c1", "page_number": 1}]}],
                    "claims": ["claim"], "abstention": {"abstain": False}}
        def close(self):
            self.closed = True
    fake = FakePipeline()
    monkeypatch.setattr("app.generation.rag_pipeline.RAGPipeline", lambda: fake)
    response = client.post("/api/ask", json={"question": "What does the paper say?"})
    assert response.status_code == 200
    assert response.json()["retrieved_evidence"][0]["chunk_id"] == "c1"
    assert response.json()["citations"][0]["chunk_id"] == "c1"
    assert fake.closed


def test_empty_question_rejected(client):
    response = client.post("/api/ask", json={"question": "   "})
    assert response.status_code == 422


def test_rag_pipeline_failure_returns_502(client, monkeypatch):
    monkeypatch.setattr("app.generation.rag_pipeline.RAGPipeline", lambda: (_ for _ in ()).throw(RuntimeError("secret")))
    response = client.post("/api/ask", json={"question": "A question"})
    assert response.status_code == 502
    assert "secret" not in response.text


def test_ingestion_failure_removes_uploaded_file_and_record(client, monkeypatch):
    def failing_ingest(path, **kwargs):
        assert path.exists()
        raise RuntimeError("bad PDF")
    monkeypatch.setattr(routes, "ingest_pdf", failing_ingest)
    response = client.post("/api/documents/upload", files={"file": ("broken.pdf", b"bad pdf", "application/pdf")})
    assert response.status_code == 422
    assert list(routes.UPLOAD_DIR.glob("*.pdf")) == []
    assert client.get("/api/documents").json() == []
