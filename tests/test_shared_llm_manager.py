from unittest.mock import Mock

import pytest

from app.generation import rag_pipeline as rag_module
from app.generation.llm_manager import LLMManager
from app.verification.claim_extractor import ClaimExtractor
from app.verification.claim_verifier import ClaimVerifier


def test_pipeline_constructs_one_shared_manager_and_uses_it_sequentially(monkeypatch):
    manager = Mock(spec=LLMManager)
    manager.generate.side_effect = [
        "A factual answer.",
        '["A factual claim."]',
        '[{"claim":"A factual claim.","verdict":"SUPPORTED",'
        '"explanation":"Evidence supports it.","evidence":[{"chunk_id":"c1"}]}]',
    ]
    constructed = []
    def manager_factory():
        constructed.append(manager)
        return manager
    monkeypatch.setattr(rag_module, "LLMManager", manager_factory)
    monkeypatch.setattr(rag_module, "TextEmbeddingModel", lambda: object())
    monkeypatch.setattr(rag_module, "VectorStore", lambda **kwargs: object())
    monkeypatch.setattr(rag_module.RAGPipeline, "_load_ready_chunks", lambda self: [])
    monkeypatch.setattr(rag_module, "BM25Retriever", lambda chunks: object())
    monkeypatch.setattr(rag_module, "HybridRetriever", lambda **kwargs: object())
    monkeypatch.setattr(rag_module, "CrossEncoderReranker", lambda: object())
    monkeypatch.setattr(rag_module, "QueryProcessor", lambda: object())
    pipeline = rag_module.RAGPipeline()

    assert len(constructed) == 1
    assert pipeline.llm is manager
    assert pipeline.claim_extractor.llm is manager
    assert pipeline.claim_verifier.llm is manager

    assert pipeline.llm.generate("answer prompt") == "A factual answer."
    claims = pipeline.claim_extractor.extract_claims("A factual answer.")
    assert claims == ["A factual claim."]
    verified = pipeline.claim_verifier.verify_claims(
        claims, {claims[0]: [{"chunk_id": "c1", "text": "evidence"}]}
    )
    assert verified[0]["verdict"] == "SUPPORTED"
    assert manager.generate.call_count == 3
    assert [call.args[0] for call in manager.generate.call_args_list] == [
        "answer prompt", manager.generate.call_args_list[1].args[0],
        manager.generate.call_args_list[2].args[0],
    ]


def test_verification_components_still_construct_manager_independently(monkeypatch):
    instances = [Mock(), Mock()]
    factory = Mock(side_effect=instances)
    monkeypatch.setattr("app.verification.claim_extractor.LLMManager", factory)
    monkeypatch.setattr("app.verification.claim_verifier.LLMManager", factory)
    extractor = ClaimExtractor()
    verifier = ClaimVerifier()
    assert factory.call_count == 2
    assert extractor.llm is instances[0]
    assert verifier.llm is instances[1]


def test_gemini_success_skips_groq_and_retry_exhaustion_calls_groq(monkeypatch):
    primary = Mock()
    primary.generate.return_value = "primary"
    groq_ctor = Mock(return_value=Mock())
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", groq_ctor)
    manager = LLMManager()
    assert manager.generate("p") == "primary"
    assert primary.generate.call_count == 1
    assert groq_ctor.call_count == 0

    primary = Mock()
    primary.generate.side_effect = [TimeoutError("timeout")] * 3
    groq = Mock()
    groq.generate.return_value = "fallback"
    groq_ctor = Mock(return_value=groq)
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", groq_ctor)
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    manager = LLMManager()
    assert manager.generate("p") == "fallback"
    assert primary.generate.call_count == 3
    assert groq_ctor.call_count == 1
    assert groq.generate.call_count == 1
