from types import SimpleNamespace

import numpy as np
import pytest

from app.api import routes
from app.ingestion.chunker import chunk_pages
from app.retrieval.vector_store import VectorStore
from Scripts.migrate_document_ids import migrate_document_id
from app.core.document_registry import (
    LEGACY_SOURCE, LEGACY_PRODUCTION_POINT_COUNT, PRODUCTION_COLLECTION, legacy_document_id,
    ensure_legacy_record, read_registry,
)
from app.generation import rag_pipeline
from app.retrieval.vector_store import REQUIRED_CHUNK_FIELDS


def chunks(doc_id, source="paper.pdf"):
    return chunk_pages([{"source": source, "page_number": 1,
                         "text": "A sentence with enough text.",
                         "metadata": {"title": "Test"}}], document_id=doc_id)


def test_vector_payload_persists_document_id(tmp_path):
    store = VectorStore(storage_path=str(tmp_path / "qdrant"), collection_name="test", vector_size=3)
    try:
        chunk = chunks("doc-a")[0]
        store.add_chunks([chunk], [np.array([0.1, 0.2, 0.3])])
        points, _ = store.client.scroll(collection_name="test", with_payload=True, with_vectors=False)
        assert points[0].payload["document_id"] == "doc-a"
    finally:
        store.close()


def test_same_filename_has_distinct_point_ids(tmp_path):
    a, b = chunks("doc-a"), chunks("doc-b")
    assert a[0]["source"] == b[0]["source"]
    assert a[0]["chunk_id"] != b[0]["chunk_id"]
    from uuid import uuid5, NAMESPACE_URL
    assert uuid5(NAMESPACE_URL, a[0]["chunk_id"]) != uuid5(NAMESPACE_URL, b[0]["chunk_id"])


def test_embedding_and_storage_flow_uses_existing_model(monkeypatch):
    seen = {}
    class Model:
        def encode(self, texts):
            seen["texts"] = texts
            return [np.array([1.0, 2.0])]
    class Store:
        def __init__(self, collection_name): seen["collection"] = collection_name
        def add_chunks(self, items, vectors): seen["payload"] = items[0]; seen["vectors"] = vectors
        def close(self): seen["closed"] = True
    monkeypatch.setattr(routes, "_embedding_model", lambda: Model())
    monkeypatch.setattr("app.retrieval.vector_store.VectorStore", Store)
    item = chunks("doc-a")[0]
    routes._persist_document_chunks([item], "doc-a")
    assert seen["payload"]["document_id"] == "doc-a"
    assert seen["texts"] == [item["text"]] and seen["closed"]


def test_embedding_failure_rolls_back_only_document(monkeypatch):
    deleted = []
    class Model:
        def encode(self, texts): raise RuntimeError("embedding failed")
    class Store:
        def __init__(self, collection_name): pass
        def delete_document_points(self, doc): deleted.append(doc)
        def close(self): pass
    monkeypatch.setattr(routes, "_embedding_model", lambda: Model())
    monkeypatch.setattr("app.retrieval.vector_store.VectorStore", Store)
    with pytest.raises(RuntimeError): routes._persist_document_chunks(chunks("doc-a"), "doc-a")
    assert deleted == ["doc-a"]


def test_upsert_failure_rolls_back_document(monkeypatch):
    deleted = []
    class Model:
        def encode(self, texts): return [np.array([1.0])]
    class Store:
        def __init__(self, collection_name): pass
        def add_chunks(self, items, vectors): raise RuntimeError("upsert failed")
        def delete_document_points(self, doc): deleted.append(doc)
        def close(self): pass
    monkeypatch.setattr(routes, "_embedding_model", lambda: Model())
    monkeypatch.setattr("app.retrieval.vector_store.VectorStore", Store)
    with pytest.raises(RuntimeError): routes._persist_document_chunks(chunks("doc-b"), "doc-b")
    assert deleted == ["doc-b"]


class FakeMigrationClient:
    def __init__(self, sources=None, existing=None):
        sources = sources or [LEGACY_SOURCE] * LEGACY_PRODUCTION_POINT_COUNT
        self.points = [SimpleNamespace(
            id=f"p{i}",
            payload={"source": src, "chunk_id": f"c{i}", "page_number": 1,
                     "chunk_index": 0, "text": "text", "metadata": {"i": i},
                     **({"document_id": existing} if existing else {})},
            vector=[float(i)] * 384,
        ) for i, src in enumerate(sources)]
    def get_collection(self, collection): return SimpleNamespace(config=SimpleNamespace(params=SimpleNamespace(vectors=SimpleNamespace(size=384, distance="Cosine"))))
    def count(self, **kwargs): return SimpleNamespace(count=len(self.points))
    def scroll(self, **kwargs): return self.points, None
    def set_payload(self, collection_name, payload, points, wait):
        for point in self.points:
            if point.id in points: point.payload.update(payload)


def test_migration_dry_run_does_not_write():
    client = FakeMigrationClient()
    result = migrate_document_id(client, PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id(), dry_run=True)
    assert result["pending_updates"] == LEGACY_PRODUCTION_POINT_COUNT and not result["payload_verified"]
    assert result["vectors_verified"] and not result["post_migration_verified"]
    assert "document_id" not in client.points[0].payload


def test_migration_is_idempotent():
    client = FakeMigrationClient()
    migrate_document_id(client, PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id(), dry_run=False)
    result = migrate_document_id(client, PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id(), dry_run=False)
    assert result["pending_updates"] == 0 and result["payload_verified"]
    assert result["vectors_verified"] and result["post_migration_verified"]


def test_migration_preserves_point_and_legacy_chunk_ids():
    client = FakeMigrationClient()
    before = [(p.id, dict(p.payload), list(p.vector)) for p in client.points]
    migrate_document_id(client, PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id(), dry_run=False)
    assert [(p.id, p.payload["chunk_id"], p.vector) for p in client.points] == [
        (point_id, payload["chunk_id"], vector)
        for point_id, payload, vector in before
    ]
    assert all(point.payload["document_id"] == legacy_document_id() for point in client.points)
    for point, (_, original_payload, _) in zip(client.points, before):
        assert {key: value for key, value in point.payload.items() if key != "document_id"} == original_payload


def test_migration_refuses_ambiguous_source_mapping():
    with pytest.raises(ValueError, match="ambiguous"):
        sources = [LEGACY_SOURCE] * (LEGACY_PRODUCTION_POINT_COUNT - 1) + ["other.pdf"]
        migrate_document_id(FakeMigrationClient(sources), PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id())


def test_migration_refuses_conflicting_identity():
    with pytest.raises(ValueError, match="conflicting"):
        migrate_document_id(FakeMigrationClient(existing="other-doc"), PRODUCTION_COLLECTION, LEGACY_SOURCE, legacy_document_id())


@pytest.mark.parametrize("kwargs, message", [
    ({"collection": "research_papers_v2"}, "restricted to the production collection"),
    ({"source": "other.pdf"}, "restricted to the validated legacy source"),
    ({"document_id": "wrong-id"}, "deterministic legacy source mapping"),
    ({"expected_count": 36}, "requires exactly 38 expected points"),
])
def test_migration_refuses_nonproduction_target_or_mapping(kwargs, message):
    arguments = {
        "collection": PRODUCTION_COLLECTION,
        "source": LEGACY_SOURCE,
        "document_id": legacy_document_id(),
    }
    arguments.update(kwargs)
    with pytest.raises(ValueError, match=message):
        migrate_document_id(FakeMigrationClient(), **arguments)


def test_legacy_document_id_is_deterministic():
    assert legacy_document_id() == legacy_document_id(LEGACY_SOURCE)
    assert legacy_document_id() != legacy_document_id("other.pdf")


def test_registry_bootstrap_preserves_existing_records(tmp_path):
    path = tmp_path / "registry.json"
    unrelated = {"other-id": {"document_id": "other-id", "status": "ready"}}
    from app.core.document_registry import write_registry
    write_registry(path, unrelated)
    records = ensure_legacy_record(path, LEGACY_SOURCE, LEGACY_PRODUCTION_POINT_COUNT)
    assert records["other-id"] == unrelated["other-id"]
    assert records[legacy_document_id()]["status"] == "ready"
    assert read_registry(path) == records


def test_payload_loader_paginates_and_preserves_payload():
    payloads = [{"chunk_id": f"c{i}", "source": "p.pdf", "page_number": 1,
                 "chunk_index": i, "text": f"text {i}", "metadata": {"m": i}}
                for i in range(5)]
    class Client:
        def scroll(self, **kwargs):
            start = kwargs.get("offset") or 0
            end = min(start + kwargs["limit"], len(payloads))
            return ([SimpleNamespace(id=str(i), payload=payloads[i]) for i in range(start, end)],
                    end if end < len(payloads) else None)
    store = VectorStore.__new__(VectorStore)
    store.client = Client(); store.collection_name = "fake"
    loaded = store.load_chunk_payloads(page_size=2)
    assert loaded == payloads


@pytest.mark.parametrize("bad", [
    {"chunk_id": "missing"},
    {"chunk_id": "c", "source": "s", "page_number": "one", "chunk_index": 0, "text": "x", "metadata": {}},
])
def test_payload_loader_rejects_malformed_records(bad):
    class Client:
        def scroll(self, **kwargs): return ([SimpleNamespace(id="point", payload=bad)], None)
    store = VectorStore.__new__(VectorStore); store.client = Client(); store.collection_name = "fake"
    with pytest.raises(ValueError, match="Malformed|Invalid"):
        store.load_chunk_payloads()


def test_payload_loader_rejects_duplicate_chunk_ids():
    payload = {"chunk_id": "same", "source": "s", "page_number": 1,
               "chunk_index": 0, "text": "x", "metadata": {}}
    class Client:
        def __init__(self): self.calls = 0
        def scroll(self, **kwargs):
            self.calls += 1
            return ([SimpleNamespace(id=str(self.calls), payload=payload)], None if self.calls == 2 else 1)
    store=VectorStore.__new__(VectorStore); store.client=Client(); store.collection_name="fake"
    with pytest.raises(ValueError, match="Duplicate"):
        store.load_chunk_payloads()


def test_rag_pipeline_builds_bm25_from_stored_payloads_not_pdf(monkeypatch, tmp_path):
    doc_id = legacy_document_id()
    from app.core.document_registry import write_registry
    write_registry(tmp_path / "registry.json", {doc_id: {"document_id": doc_id,
        "original_filename": LEGACY_SOURCE, "status": "ready"}})
    monkeypatch.setattr(rag_pipeline, "REGISTRY_PATH", tmp_path / "registry.json")
    payloads = [{"chunk_id": f"c{i}", "source": LEGACY_SOURCE, "page_number": 1,
                 "chunk_index": i, "text": f"stored {i}", "metadata": {}, "document_id": doc_id}
                for i in range(38)]
    class Store:
        def __init__(self, collection_name): self.collection_name=collection_name
        def load_chunk_payloads(self): return [dict(p) for p in payloads]
        def close(self): pass
    class BM25:
        def __init__(self, chunks): self.chunks=chunks
    class Dummy:
        def __init__(self, *args, **kwargs): pass
    monkeypatch.setattr(rag_pipeline, "VectorStore", Store)
    monkeypatch.setattr(rag_pipeline, "TextEmbeddingModel", Dummy)
    monkeypatch.setattr(rag_pipeline, "BM25Retriever", BM25)
    for name in ("HybridRetriever", "CrossEncoderReranker", "QueryProcessor", "LLMManager",
                 "ClaimExtractor", "ClaimVerifier", "AbstentionController"):
        monkeypatch.setattr(rag_pipeline, name, Dummy)
    pipeline = rag_pipeline.RAGPipeline(pdf_path="must-not-be-read")
    assert pipeline.vector_store.collection_name == "research_papers"
    assert len(pipeline.bm25_retriever.chunks) == 38
    assert [c["text"] for c in pipeline.bm25_retriever.chunks] == [f"stored {i}" for i in range(38)]


def test_evaluation_pipeline_reads_only_frozen_collection_without_registry_bootstrap(monkeypatch):
    seen = {}
    payloads = [{"chunk_id": "legacy_chunk", "source": LEGACY_SOURCE,
                 "page_number": 1, "chunk_index": 0, "text": "evaluation payload",
                 "metadata": {}}]

    class Store:
        def __init__(self, collection_name):
            seen["collection"] = collection_name
            self.collection_name = collection_name
        def load_chunk_payloads(self): return [dict(payload) for payload in payloads]
        def close(self): pass

    class BM25:
        def __init__(self, chunks): self.chunks = chunks

    class Dummy:
        def __init__(self, *args, **kwargs): pass

    monkeypatch.setattr(rag_pipeline, "VectorStore", Store)
    monkeypatch.setattr(rag_pipeline, "TextEmbeddingModel", Dummy)
    monkeypatch.setattr(rag_pipeline, "BM25Retriever", BM25)
    monkeypatch.setattr(rag_pipeline, "read_registry", lambda *args: pytest.fail("evaluation must not read production registry"))
    for name in ("HybridRetriever", "CrossEncoderReranker", "QueryProcessor", "LLMManager",
                 "ClaimExtractor", "ClaimVerifier", "AbstentionController"):
        monkeypatch.setattr(rag_pipeline, name, Dummy)

    pipeline = rag_pipeline.RAGPipeline(collection_name="research_papers_v2")

    assert seen["collection"] == "research_papers_v2"
    assert pipeline.bm25_retriever.chunks == payloads


def test_production_loader_assigns_legacy_identity_in_memory_after_mapping_check(monkeypatch, tmp_path):
    doc_id = legacy_document_id()
    payloads = [{
        "chunk_id": f"legacy-{i}", "source": LEGACY_SOURCE, "page_number": 1,
        "chunk_index": i, "text": f"stored legacy chunk {i}", "metadata": {},
    } for i in range(LEGACY_PRODUCTION_POINT_COUNT)]

    class Store:
        collection_name = PRODUCTION_COLLECTION
        def load_chunk_payloads(self): return [dict(payload) for payload in payloads]

    monkeypatch.setattr(rag_pipeline, "REGISTRY_PATH", tmp_path / "registry.json")
    pipeline = rag_pipeline.RAGPipeline.__new__(rag_pipeline.RAGPipeline)
    pipeline.vector_store = Store()

    loaded = pipeline._load_ready_chunks()

    assert len(loaded) == LEGACY_PRODUCTION_POINT_COUNT
    assert all(chunk["document_id"] == doc_id for chunk in loaded)
    record = read_registry(tmp_path / "registry.json")[doc_id]
    assert record["status"] == "ready"
    assert record["chunk_count"] == LEGACY_PRODUCTION_POINT_COUNT
