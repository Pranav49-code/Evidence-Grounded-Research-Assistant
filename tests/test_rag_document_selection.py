from types import SimpleNamespace

import pytest

from app.generation import rag_pipeline as rag_module
from app.generation.rag_pipeline import RAGPipeline
from app.verification.claim_verifier import ClaimVerifier


def evidence_chunk(chunk_id="chunk-a", document_id="doc-a"):
    return {
        "chunk_id": chunk_id,
        "document_id": document_id,
        "source": "paper.pdf",
        "page_number": 3,
        "chunk_index": 1,
        "text": "evidence text",
        "metadata": {"title": "Paper"},
        "dense_rank": 1,
        "bm25_rank": 1,
        "rrf_score": 2 / 61,
        "rerank_score": 0.9,
    }


class Hybrid:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def search(self, query, **kwargs):
        self.calls.append((query, kwargs))
        if self.error:
            raise self.error
        selection = kwargs.get("document_ids")
        if selection is not None and "doc-a" not in selection:
            return []
        return [evidence_chunk()]


class BM25:
    def __init__(self):
        self.calls = []
        self.chunks = [evidence_chunk("claim-a", "doc-a"), evidence_chunk("claim-b", "doc-b")]

    def search(self, query, limit=5, document_ids=None):
        self.calls.append((query, limit, document_ids))
        selected = None if document_ids is None else set(document_ids)
        results = [item for item in self.chunks if selected is None or item["document_id"] in selected]
        return [dict(item, score=1.0) for item in results[:limit]]


def make_pipeline(monkeypatch, *, hybrid_error=None):
    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline.top_k = 5
    pipeline.candidate_k = 10
    pipeline.query_processor = SimpleNamespace(process=lambda q: f"processed:{q}")
    pipeline.hybrid_retriever = Hybrid(hybrid_error)
    pipeline.reranker = SimpleNamespace(rerank=lambda query, docs, top_k: docs[:top_k])
    pipeline.llm = SimpleNamespace(generate=lambda prompt: "Generated answer")
    pipeline.claim_extractor = SimpleNamespace(extract_claims=lambda answer: ["verified claim"])
    pipeline.bm25_retriever = BM25()

    def verify(claims, evidence_by_claim):
        pipeline.verified_input = evidence_by_claim
        return [{
            "claim": claims[0], "verdict": "SUPPORTED", "explanation": "Supported.",
            "evidence": [{"chunk_id": item["chunk_id"], "document_id": item["document_id"]}
                         for item in evidence_by_claim[claims[0]]],
        }]
    pipeline.claim_verifier = SimpleNamespace(verify_claims=verify)
    pipeline.abstention_controller = SimpleNamespace(
        should_abstain=lambda retrieved, results: {"abstain": False, "reason": "verified"}
    )
    prompts = {}
    monkeypatch.setattr(rag_module, "build_rag_prompt", lambda question, docs: prompts.update({"question": question, "docs": docs}) or "PROMPT")
    pipeline.prompts = prompts
    return pipeline


def test_no_selection_preserves_unfiltered_call_behavior_and_original_prompt(monkeypatch):
    pipeline = make_pipeline(monkeypatch)

    result = pipeline.ask("Original question?")

    query, kwargs = pipeline.hybrid_retriever.calls[0]
    assert query == "processed:Original question?"
    assert "document_ids" not in kwargs
    assert pipeline.bm25_retriever.calls[0] == ("verified claim", 2, None)
    assert pipeline.prompts["question"] == "Original question?"
    assert result["question"] == "Original question?"


@pytest.mark.parametrize("document_ids", [["doc-a"], ["doc-a", "doc-b"]])
def test_selection_reaches_hybrid_and_claim_evidence(monkeypatch, document_ids):
    pipeline = make_pipeline(monkeypatch)

    result = pipeline.ask("Original question?", document_ids=document_ids)

    selection = tuple(document_ids)
    assert pipeline.hybrid_retriever.calls[0][1]["document_ids"] == selection
    assert pipeline.bm25_retriever.calls[0][2] == selection
    assert all(item["document_id"] in document_ids for item in result["evidence_by_claim"]["verified claim"])
    assert all(item["document_id"] in document_ids for item in pipeline.verified_input["verified claim"])


def test_explicit_empty_selection_is_rejected_before_retrieval_or_generation(monkeypatch):
    pipeline = make_pipeline(monkeypatch)

    with pytest.raises(ValueError, match="must not be empty"):
        pipeline.ask("Question", document_ids=[])

    assert pipeline.hybrid_retriever.calls == []


def test_legacy_dense_filter_error_propagates_without_generation(monkeypatch):
    pipeline = make_pipeline(monkeypatch, hybrid_error=ValueError("legacy dense filter unavailable"))
    generated = []
    pipeline.llm.generate = lambda prompt: generated.append(prompt)

    with pytest.raises(ValueError, match="legacy dense filter unavailable"):
        pipeline.ask("Question", document_ids=["legacy-id"])

    assert generated == []
    assert pipeline.bm25_retriever.calls == []


def test_unselected_document_cannot_enter_claim_verification_evidence(monkeypatch):
    pipeline = make_pipeline(monkeypatch)

    pipeline.ask("Question", document_ids=["doc-a"])

    evidence = pipeline.verified_input["verified claim"]
    assert evidence
    assert {item["document_id"] for item in evidence} == {"doc-a"}


def test_unknown_selection_stays_filtered_and_does_not_fall_back(monkeypatch):
    pipeline = make_pipeline(monkeypatch)

    result = pipeline.ask("Question", document_ids=["unknown-doc"])

    assert pipeline.hybrid_retriever.calls[0][1]["document_ids"] == ("unknown-doc",)
    assert result["retrieved_chunks"] == []
    assert pipeline.bm25_retriever.calls[0][2] == ("unknown-doc",)
    assert pipeline.verified_input["verified claim"] == []


def test_claim_citation_preserves_available_document_identity():
    verifier = ClaimVerifier.__new__(ClaimVerifier)
    verifier.llm = SimpleNamespace(generate=lambda prompt: (
        '[{"claim":"claim","verdict":"SUPPORTED","explanation":"Supported by evidence.",'
        '"evidence":[{"chunk_id":"chunk-a"}]}]'
    ))
    evidence = [{
        "chunk_id": "chunk-a", "document_id": "doc-a", "source": "paper.pdf",
        "page_number": 3, "text": "evidence text",
    }]

    result = verifier.verify_claims(["claim"], {"claim": evidence})

    assert result[0]["evidence"] == [{
        "chunk_id": "chunk-a", "document_id": "doc-a",
        "source": "paper.pdf", "page_number": 3,
    }]
