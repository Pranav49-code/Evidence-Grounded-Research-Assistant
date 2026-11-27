import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.ingestion import pipeline
from app.ingestion.chunker import chunk_pages


def page(source="same.pdf"):
    return {"source": source, "page_number": 1,
            "text": "A first sentence. A second sentence.",
            "metadata": {"title": "Paper"}}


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


def test_document_ids_are_uuid_and_unique():
    first, second = uuid.uuid4(), uuid.uuid4()
    assert first != second
    assert uuid.UUID(str(first)) == first


def test_document_id_propagates_through_ingestion(monkeypatch, tmp_path):
    seen = {}
    def fake_load(path, document_id=None, source=None):
        seen.update(document_id=document_id, source=source)
        return [page(source)]
    monkeypatch.setattr(pipeline, "load_pdf", fake_load)
    result = pipeline.ingest_pdf(tmp_path / "stored.pdf", document_id="doc-1", original_filename="same.pdf")
    assert seen == {"document_id": "doc-1", "source": "same.pdf"}
    assert result[0]["document_id"] == "doc-1"


def test_chunks_include_document_id_and_preserve_metadata():
    chunks = chunk_pages([page()], document_id="doc-a")
    assert chunks[0]["document_id"] == "doc-a"
    assert chunks[0]["source"] == "same.pdf"
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["chunk_index"] == 0
    assert chunks[0]["metadata"] == {"title": "Paper"}


def test_same_basename_documents_have_distinct_chunk_ids():
    a = chunk_pages([page()], document_id="doc-a")
    b = chunk_pages([page()], document_id="doc-b")
    assert a[0]["source"] == b[0]["source"]
    assert a[0]["chunk_id"] != b[0]["chunk_id"]


def test_legacy_chunk_id_unchanged_without_document_id():
    assert chunk_pages([page()])[0]["chunk_id"] == "same.pdf_p1_c0"


def test_registry_create_update_and_reload(tmp_path, monkeypatch):
    monkeypatch.setattr(routes, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(routes, "REGISTRY_PATH", tmp_path / "registry.json")
    record = {"document_id": "doc-a", "status": "ingesting"}
    routes._write_registry({"doc-a": record})
    assert routes._read_registry() == {"doc-a": record}
    record["status"] = "ready"
    routes._write_registry({"doc-a": record})
    assert routes._read_registry()["doc-a"]["status"] == "ready"


def test_upload_same_filename_gets_distinct_document_ids(client, monkeypatch):
    monkeypatch.setattr(routes, "ingest_pdf", lambda path, **kwargs: [])
    one = client.post("/api/documents/upload", files={"file": ("same.pdf", b"one", "application/pdf")}).json()
    two = client.post("/api/documents/upload", files={"file": ("same.pdf", b"two", "application/pdf")}).json()
    assert one["document_id"] != two["document_id"]
    assert one["stored_filename"] != two["stored_filename"]
