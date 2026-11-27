from types import SimpleNamespace

import numpy as np
import pytest
from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue

from app.core.document_registry import legacy_document_id
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.vector_store import VectorStore


class FakeDenseClient:
    def __init__(self, points=None, legacy_count=0):
        self.points = points or []
        self.legacy_count = legacy_count
        self.query_calls = []
        self.count_calls = []

    def query_points(self, **kwargs):
        self.query_calls.append(kwargs)
        return SimpleNamespace(points=self.points)

    def count(self, **kwargs):
        self.count_calls.append(kwargs)
        return SimpleNamespace(count=self.legacy_count)


def make_vector_store(client, collection="test"):
    store = VectorStore.__new__(VectorStore)
    store.client = client
    store.collection_name = collection
    return store


def test_dense_no_filter_preserves_baseline_search_arguments_and_results():
    point = SimpleNamespace(id="point-1", payload={"chunk_id": "chunk-1"})
    client = FakeDenseClient([point])
    store = make_vector_store(client)

    results = store.search(np.array([0.25, 0.75]), limit=7)

    assert results == [point]
    assert client.query_calls == [{
        "collection_name": "test",
        "query": [0.25, 0.75],
        "limit": 7,
        "with_payload": True,
    }]


def test_dense_single_document_uses_exact_payload_filter():
    client = FakeDenseClient()
    store = make_vector_store(client)

    store.search(np.array([1.0]), document_ids=["doc-a"])

    payload_filter = client.query_calls[0]["query_filter"]
    condition = payload_filter.must[0]
    assert isinstance(payload_filter, Filter)
    assert isinstance(condition, FieldCondition)
    assert condition.key == "document_id"
    assert isinstance(condition.match, MatchValue)
    assert condition.match.value == "doc-a"


def test_dense_multiple_documents_use_any_of_filter():
    client = FakeDenseClient()
    store = make_vector_store(client)

    store.search(np.array([1.0]), document_ids=["doc-a", "doc-b"])

    match = client.query_calls[0]["query_filter"].must[0].match
    assert isinstance(match, MatchAny)
    assert set(match.any) == {"doc-a", "doc-b"}


def test_dense_empty_and_unknown_selection_cannot_become_unfiltered():
    client = FakeDenseClient()
    store = make_vector_store(client)

    assert store.search(np.array([1.0]), document_ids=[]) == []
    assert client.query_calls == []

    assert store.search(np.array([1.0]), document_ids=["unknown-doc"]) == []
    assert len(client.query_calls) == 1
    assert client.query_calls[0]["query_filter"].must[0].match.value == "unknown-doc"


def test_dense_legacy_selection_fails_explicitly_until_payload_migration():
    client = FakeDenseClient(legacy_count=0)
    store = make_vector_store(client, collection="research_papers")

    with pytest.raises(ValueError, match="Legacy document filtering is unavailable"):
        store.search(np.array([1.0]), document_ids=[legacy_document_id()])

    assert client.count_calls
    assert client.query_calls == []


def test_dense_legacy_selection_is_allowed_when_all_legacy_payloads_are_tagged():
    client = FakeDenseClient(legacy_count=38)
    store = make_vector_store(client, collection="research_papers")

    store.search(np.array([1.0]), document_ids=[legacy_document_id()])

    assert len(client.query_calls) == 1
    assert client.query_calls[0]["query_filter"].must[0].match.value == legacy_document_id()


def bm25_chunks():
    return [
        {
            "chunk_id": "legacy-1",
            "document_id": legacy_document_id(),
            "source": "Fake news 3 ..pdf",
            "page_number": 1,
            "chunk_index": 0,
            "text": "fake news detection model metrics performance",
            "metadata": {"title": "legacy paper", "extra": 1},
        },
        {
            "chunk_id": "doc-a-1",
            "document_id": "doc-a",
            "source": "same-name.pdf",
            "page_number": 2,
            "chunk_index": 1,
            "text": "fake news detection model evaluation",
            "metadata": {"title": "paper A", "nested": {"value": 2}},
        },
        {
            "chunk_id": "doc-b-1",
            "document_id": "doc-b",
            "source": "same-name.pdf",
            "page_number": 3,
            "chunk_index": 2,
            "text": "fake news performance metrics accuracy",
            "metadata": {"title": "paper B"},
        },
        {
            "chunk_id": "doc-c-1",
            "document_id": "doc-c",
            "source": "other.pdf",
            "page_number": 4,
            "chunk_index": 3,
            "text": "weather forecast and rainfall prediction",
            "metadata": {"title": "unrelated"},
        },
    ]


def test_bm25_no_filter_matches_prechange_global_ranking():
    chunks = bm25_chunks()
    retriever = BM25Retriever(chunks)
    query = "fake news performance metrics"
    expected_order = retriever.bm25.get_scores(retriever._tokenize(query)).argsort()[::-1]
    expected = [
        chunks[index]["chunk_id"]
        for index in expected_order[:3]
        if retriever.bm25.get_scores(retriever._tokenize(query))[index] > 0
    ]

    actual = retriever.search(query, limit=3)

    assert [item["chunk_id"] for item in actual] == expected


def test_bm25_single_multi_empty_and_unknown_document_selections():
    retriever = BM25Retriever(bm25_chunks())
    query = "fake news performance metrics"

    one = retriever.search(query, limit=10, document_ids=["doc-a"])
    many = retriever.search(query, limit=10, document_ids=["doc-a", "doc-b"])

    assert one and {item["document_id"] for item in one} == {"doc-a"}
    assert many and {item["document_id"] for item in many} == {"doc-a", "doc-b"}
    assert retriever.search(query, document_ids=[]) == []
    assert retriever.search(query, document_ids=["unknown-doc"]) == []


def test_bm25_filter_preserves_full_chunk_metadata_and_legacy_identity():
    chunks = bm25_chunks()
    retriever = BM25Retriever(chunks)

    result = retriever.search(
        "fake news detection model metrics",
        limit=10,
        document_ids=[legacy_document_id()],
    )

    assert result
    assert all(item["document_id"] == legacy_document_id() for item in result)
    original = next(chunk for chunk in chunks if chunk["chunk_id"] == result[0]["chunk_id"])
    for key, value in original.items():
        assert result[0][key] == value
    assert isinstance(result[0]["score"], float)


def test_bm25_tokenizer_and_global_corpus_statistics_are_unchanged():
    retriever = BM25Retriever(bm25_chunks())

    assert retriever._tokenize("Fake-news, model 42!") == ["fake", "news", "model", "42"]
    assert retriever.tokenized_corpus[0] == retriever._tokenize(bm25_chunks()[0]["text"])
    assert retriever.bm25.corpus_size == len(bm25_chunks())
    assert len(retriever.bm25.idf) > 0
