import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.generation import rag_pipeline as rag_module
from app.generation.rag_pipeline import RAGPipeline
from app.api.schemas import AskResponse
from app.verification.abstention import AbstentionController
from app.verification.claim_verifier import ClaimVerifier


CHUNK = {
    "chunk_id": "chunk-evidence-1",
    "document_id": "document-1",
    "source": "study.pdf",
    "page_number": 4,
    "chunk_index": 2,
    "text": "The study reports that the model achieved 91% accuracy.",
    "metadata": {"title": "Study"},
    "dense_rank": 1,
    "bm25_rank": 1,
    "rrf_score": 0.03,
    "rerank_score": 0.91,
}
CLAIM = "The model achieved 91% accuracy."


@pytest.mark.parametrize(
    ("verdict", "expected_evidence"),
    [
        ("SUPPORTED", [{"chunk_id": CHUNK["chunk_id"]}]),
        ("CONTRADICTED", [{"chunk_id": CHUNK["chunk_id"]}]),
        ("NOT_ENOUGH_EVIDENCE", []),
    ],
)
def test_verifier_preserves_verdict_and_only_associates_claim_evidence(
    verdict, expected_evidence
):
    llm = SimpleNamespace(generate=lambda _prompt: json.dumps([{
        "claim": CLAIM,
        "verdict": verdict,
        "explanation": f"Mock explanation for {verdict}.",
        "evidence": expected_evidence,
    }]))
    verifier = ClaimVerifier(llm=llm)

    results = verifier.verify_claims(
        [CLAIM],
        {CLAIM: [CHUNK], "another claim": [{**CHUNK, "chunk_id": "other"}]},
    )

    assert results == [{
        "claim": CLAIM,
        "verdict": verdict,
        "explanation": f"Mock explanation for {verdict}.",
        "evidence": ([{
            "chunk_id": CHUNK["chunk_id"],
            "source": CHUNK["source"],
            "page_number": CHUNK["page_number"],
            "document_id": CHUNK["document_id"],
        }] if verdict != "NOT_ENOUGH_EVIDENCE" else []),
    }]


def test_verifier_rejects_support_without_evidence_and_cross_claim_reference():
    verifier = ClaimVerifier(llm=SimpleNamespace(generate=lambda _prompt: json.dumps([{
        "claim": CLAIM, "verdict": "SUPPORTED", "explanation": "Claim is supported.",
        "evidence": [{"chunk_id": "belongs-to-another-claim"}],
    }])))

    with pytest.raises(ValueError, match="Unknown evidence ID"):
        verifier.verify_claims([CLAIM], {CLAIM: [CHUNK]})

    no_evidence = ClaimVerifier(llm=SimpleNamespace(generate=lambda _prompt: json.dumps([{
        "claim": CLAIM, "verdict": "SUPPORTED", "explanation": "Claim is supported.",
        "evidence": [],
    }])))
    with pytest.raises(ValueError, match="must cite evidence"):
        no_evidence.verify_claims([CLAIM], {CLAIM: [CHUNK]})


@pytest.mark.parametrize(
    ("chunks", "results", "should_abstain"),
    [
        ([CHUNK], [{"verdict": "SUPPORTED"}], False),
        ([CHUNK], [{"verdict": "SUPPORTED"}, {"verdict": "NOT_ENOUGH_EVIDENCE"}], True),
        ([CHUNK], [{"verdict": "CONTRADICTED"}], True),
        ([], [{"verdict": "SUPPORTED"}], True),
        ([CHUNK], [], True),
        ([CHUNK], [{"verdict": "UNKNOWN"}], True),
    ],
)
def test_existing_abstention_policy(chunks, results, should_abstain):
    decision = AbstentionController().should_abstain(chunks, results)
    assert decision["abstain"] is should_abstain
    assert isinstance(decision["reason"], str) and decision["reason"]


class SequentialMockManager:
    def __init__(self, verification_verdict):
        self.calls = []
        self.verification_verdict = verification_verdict

    def generate(self, prompt):
        self.calls.append(prompt)
        if len(self.calls) == 1:
            return "Generated draft answer, kept separately from the verified answer."
        if len(self.calls) == 2:
            return json.dumps([CLAIM])
        evidence = [{"chunk_id": CHUNK["chunk_id"]}] if self.verification_verdict != "NOT_ENOUGH_EVIDENCE" else []
        return json.dumps([{
            "claim": CLAIM,
            "verdict": self.verification_verdict,
            "explanation": "Mocked evidence assessment.",
            "evidence": evidence,
        }])


def make_mocked_rag(monkeypatch, verdict):
    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline.top_k = 5
    pipeline.candidate_k = 10
    pipeline.query_processor = SimpleNamespace(process=lambda question: question)
    pipeline.hybrid_retriever = SimpleNamespace(search=lambda *args, **kwargs: [CHUNK])
    pipeline.reranker = SimpleNamespace(rerank=lambda _query, candidates, top_k: candidates[:top_k])
    pipeline.llm = SequentialMockManager(verdict)
    from app.verification.claim_extractor import ClaimExtractor

    pipeline.claim_extractor = ClaimExtractor(llm=pipeline.llm)
    pipeline.claim_verifier = ClaimVerifier(llm=pipeline.llm)
    pipeline.abstention_controller = AbstentionController()
    pipeline.bm25_retriever = SimpleNamespace(search=lambda _query, limit=5: [CHUNK][:limit])
    monkeypatch.setattr(rag_module, "build_rag_prompt", lambda _question, _chunks: "mock answer prompt")
    return pipeline


@pytest.mark.parametrize(
    ("verdict", "expected_status"),
    [("SUPPORTED", "VERIFIED"), ("NOT_ENOUGH_EVIDENCE", "ABSTAINED")],
)
def test_rag_and_api_response_contract_with_mocked_generation(monkeypatch, verdict, expected_status):
    pipeline = make_mocked_rag(monkeypatch, verdict)
    result = pipeline.ask("What accuracy did the study report?")

    assert len(pipeline.llm.calls) == 3
    assert result["status"] == expected_status
    assert result["generated_answer"] == "Generated draft answer, kept separately from the verified answer."
    assert result["verification_results"][0]["claim"] == CLAIM
    assert result["verification_results"][0]["verdict"] == verdict
    assert result["retrieved_chunks"][0]["chunk_id"] == CHUNK["chunk_id"]
    if expected_status == "VERIFIED":
        assert result["answer"] == result["generated_answer"]
        assert result["abstention"]["abstain"] is False
    else:
        assert result["answer"] != result["generated_answer"]
        assert result["answer"].startswith("I cannot present this answer")
        assert result["abstention"]["abstain"] is True

    class FakePipeline:
        def ask(self, question):
            assert question == "What accuracy did the study report?"
            return result

        def close(self):
            pass

    monkeypatch.setattr("app.generation.rag_pipeline.RAGPipeline", FakePipeline)
    with TestClient(app) as client:
        response = client.post("/api/ask", json={"question": "What accuracy did the study report?"})

    assert response.status_code == 200
    body = response.json()
    parsed = AskResponse.model_validate(body)
    assert parsed.status == expected_status
    assert parsed.answer == result["answer"]
    assert parsed.generated_answer == result["generated_answer"]
    assert parsed.retrieved_evidence[0].chunk_id == CHUNK["chunk_id"]
    assert parsed.citations == result["verification_results"][0]["evidence"]
    assert parsed.claims == [CLAIM]
    assert parsed.verification_results[0]["claim"] == CLAIM
    assert parsed.abstention["abstain"] is (expected_status == "ABSTAINED")
