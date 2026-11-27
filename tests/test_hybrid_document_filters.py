from types import SimpleNamespace

import numpy as np
import pytest

from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker


def chunk(chunk_id, document_id="doc-a", text=None, **extra):
    value = {
        "chunk_id": chunk_id,
        "source": "paper.pdf",
        "page_number": 2,
        "chunk_index": 4,
        "text": text or f"text for {chunk_id}",
        "metadata": {"title": "Example", "nested": {"key": "value"}},
    }
    if document_id is not ...:
        value["document_id"] = document_id
    value.update(extra)
    return value


class Embedding:
    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(texts)
        return [np.array([0.1, 0.9])]


class Dense:
    def __init__(self, results=(), error=None):
        self.results = list(results)
        self.error = error
        self.calls = []

    def search(self, query_vector, limit=5, document_ids=None):
        self.calls.append({"query_vector": query_vector, "limit": limit, "document_ids": document_ids})
        if self.error:
            raise self.error
        selected = None if document_ids is None else set(document_ids)
        eligible = [
            item for item in self.results
            if selected is None or item.payload.get("document_id") in selected
        ]
        return eligible[:limit]


class BM25:
    def __init__(self, results=(), error=None):
        self.results = list(results)
        self.error = error
        self.calls = []

    def search(self, query, limit=5, document_ids=None):
        self.calls.append({"query": query, "limit": limit, "document_ids": document_ids})
        if self.error:
            raise self.error
        selected = None if document_ids is None else set(document_ids)
        eligible = [
            item for item in self.results
            if selected is None or item.get("document_id") in selected
        ]
        return eligible[:limit]


def dense_result(value, score=0.8):
    return SimpleNamespace(payload=value, score=score)


def make_hybrid(dense=(), bm25=(), *, dense_error=None, bm25_error=None):
    embedding = Embedding()
    vector = Dense(dense, dense_error)
    lexical = BM25(bm25, bm25_error)
    retriever = HybridRetriever(embedding, vector, lexical)
    return retriever, embedding, vector, lexical


def test_selection_is_propagated_identically_and_limits_are_preserved():
    a = chunk("a", "doc-a")
    b = chunk("b", "doc-b")
    retriever, _, dense, bm25 = make_hybrid(
        [dense_result(a), dense_result(b)], [dict(a, score=2), dict(b, score=1)]
    )
    selection = (item for item in ["doc-a", "doc-b"])

    results = retriever.search(
        "question", limit=8, dense_limit=11, bm25_limit=13,
        document_ids=selection,
    )

    assert dense.calls[0]["document_ids"] == bm25.calls[0]["document_ids"]
    assert set(dense.calls[0]["document_ids"]) == {"doc-a", "doc-b"}
    assert dense.calls[0]["limit"] == 11
    assert bm25.calls[0]["limit"] == 13
    assert len(results) == 2


def test_none_keeps_previous_unfiltered_call_and_rrf_baseline():
    a, b, c = chunk("a"), chunk("b"), chunk("c")
    retriever, _, dense, bm25 = make_hybrid(
        [dense_result(a, 0.91), dense_result(b, 0.82)],
        [dict(b, score=3.0), dict(c, score=2.0)],
    )

    results = retriever.search("question", limit=3, dense_limit=2, bm25_limit=2)

    assert dense.calls[0]["document_ids"] is None
    assert bm25.calls[0]["document_ids"] is None
    assert [item["chunk_id"] for item in results] == ["b", "a", "c"]
    by_id = {item["chunk_id"]: item for item in results}
    assert by_id["b"]["rrf_score"] == pytest.approx(1 / 62 + 1 / 61)
    assert by_id["a"]["rrf_score"] == pytest.approx(1 / 61)
    assert by_id["c"]["rrf_score"] == pytest.approx(1 / 62)


@pytest.mark.parametrize("selection", [["doc-a"], ["doc-a", "doc-b"]])
def test_single_and_multiple_selection_restrict_both_candidate_sources(selection):
    a, b, c = chunk("a", "doc-a"), chunk("b", "doc-b"), chunk("c", "doc-c")
    retriever, _, dense, bm25 = make_hybrid(
        [dense_result(a), dense_result(b), dense_result(c)],
        [dict(a, score=3), dict(b, score=2), dict(c, score=1)],
    )

    results = retriever.search("question", limit=10, document_ids=selection)

    expected = set(selection)
    assert {item["document_id"] for item in results} <= expected
    assert {item["document_id"] for item in results} == expected
    assert dense.calls[0]["document_ids"] == bm25.calls[0]["document_ids"]


def test_empty_selection_returns_no_candidates_without_calling_retrievers():
    retriever, embedding, dense, bm25 = make_hybrid()

    assert retriever.search("question", document_ids=[]) == []
    assert embedding.calls == []
    assert dense.calls == []
    assert bm25.calls == []


def test_dense_legacy_filter_error_propagates_without_bm25_partial_result():
    dense_error = ValueError("Legacy document filtering is unavailable")
    retriever, _, dense, bm25 = make_hybrid(
        [dense_result(chunk("dense"))],
        [dict(chunk("lexical"), score=1.0)],
        dense_error=dense_error,
    )

    with pytest.raises(ValueError, match="Legacy document filtering"):
        retriever.search("question", document_ids=["legacy-doc"])

    assert len(dense.calls) == 1
    assert bm25.calls == []


def test_bm25_rejection_fails_whole_hybrid_call():
    retriever, _, dense, bm25 = make_hybrid(
        [dense_result(chunk("dense"))],
        bm25_error=ValueError("selection rejected"),
    )

    with pytest.raises(ValueError, match="selection rejected"):
        retriever.search("question", document_ids=["doc-a"])

    assert len(dense.calls) == 1
    assert len(bm25.calls) == 1


def test_duplicate_chunk_ids_in_different_documents_are_not_merged():
    left = chunk("same-id", "doc-left", text="left document text")
    right = chunk("same-id", "doc-right", text="right document text")
    retriever, _, _, _ = make_hybrid(
        [dense_result(left, 0.9)], [dict(right, score=4.0)]
    )

    results = retriever.search("question", limit=5)

    assert len(results) == 2
    assert {(item["document_id"], item["text"]) for item in results} == {
        ("doc-left", "left document text"),
        ("doc-right", "right document text"),
    }


def test_same_chunk_identity_is_deduplicated_and_metadata_survives_fusion():
    original = chunk("same", "doc-a", text="shared evidence")
    from_dense = dense_result(dict(original), 0.75)
    from_bm25 = dict(original, score=6.5)
    retriever, _, _, _ = make_hybrid([from_dense], [from_bm25])

    results = retriever.search("question", limit=5)

    assert len(results) == 1
    item = results[0]
    for key in ("chunk_id", "document_id", "source", "page_number", "chunk_index", "text", "metadata"):
        assert item[key] == original[key]
    assert item["dense_rank"] == item["bm25_rank"] == 1
    assert item["dense_score"] == pytest.approx(0.75)
    assert item["bm25_score"] == pytest.approx(6.5)
    assert item["rrf_score"] == pytest.approx(2 / 61)


def test_missing_or_malformed_document_ids_keep_chunk_id_fallback_deduplication():
    dense_chunk = chunk("same", document_id=None)
    lexical_chunk = chunk("same", document_id=17, score=2.0)
    retriever, _, _, _ = make_hybrid([dense_result(dense_chunk)], [lexical_chunk])

    results = retriever.search("question")

    assert len(results) == 1
    assert "document_id" in results[0] and results[0]["document_id"] is None


def test_reranker_preserves_all_available_document_metadata():
    item = chunk("chunk-1", "doc-a")

    class Model:
        def predict(self, pairs, batch_size, show_progress_bar):
            assert pairs == [("question", item["text"])]
            return [0.87]

    reranker = CrossEncoderReranker.__new__(CrossEncoderReranker)
    reranker.model = Model()
    result = reranker.rerank("question", [item], top_k=1)[0]

    for key in ("chunk_id", "document_id", "source", "page_number", "chunk_index", "text", "metadata"):
        assert result[key] == item[key]
    assert result["rerank_score"] == pytest.approx(0.87)


def test_reranker_receives_only_filtered_hybrid_candidates():
    selected = chunk("selected", "doc-a")
    excluded = chunk("excluded", "doc-b")
    retriever, _, _, _ = make_hybrid(
        [dense_result(selected), dense_result(excluded)],
        [dict(selected, score=2), dict(excluded, score=1)],
    )

    class CapturingReranker:
        def __init__(self):
            self.received = None

        def rerank(self, query, documents, top_k):
            self.received = documents
            return documents[:top_k]

    reranker = CapturingReranker()
    candidates = retriever.search("question", limit=10, document_ids=["doc-a"])
    final = reranker.rerank("question", candidates, top_k=5)

    assert len(reranker.received) == 1
    assert reranker.received[0]["document_id"] == "doc-a"
    assert final == candidates
