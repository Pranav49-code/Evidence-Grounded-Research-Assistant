import logging

import pytest
from unittest.mock import Mock
from fastapi.testclient import TestClient

from app.api import routes
from app.generation.llm_manager import LLMManager
from app.main import app
from app.generation import local_failure_injection as injection
from app.generation.llm import GeminiLLM


@pytest.fixture
def client(tmp_path, monkeypatch):
    root = tmp_path / "documents"
    monkeypatch.setattr(routes, "DATA_ROOT", root)
    monkeypatch.setattr(routes, "UPLOAD_DIR", root / "uploads")
    monkeypatch.setattr(routes, "REGISTRY_PATH", root / "registry.json")
    with TestClient(app) as test_client:
        yield test_client


def manager(primary_error, fallback_error=None):
    primary_error.status_code = 503
    if fallback_error is not None:
        fallback_error.status_code = 503
    instance = LLMManager.__new__(LLMManager)
    instance.primary = type("Primary", (), {"generate": lambda self, prompt: (_ for _ in ()).throw(primary_error)})()
    instance.fallback = type("Fallback", (), {"generate": lambda self, prompt: "ok" if fallback_error is None else (_ for _ in ()).throw(fallback_error)})()
    return instance


def test_gemini_failure_is_logged_and_secret_redacted(caplog):
    error = RuntimeError("authorization: Bearer super-secret-token")
    subject = manager(error)
    with caplog.at_level(logging.WARNING):
        assert subject.generate("prompt") == "ok"
    assert "provider=Gemini" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "super-secret-token" not in caplog.text
    assert "[REDACTED]" in caplog.text


def test_gemini_success_does_not_initialize_or_call_groq(monkeypatch):
    primary = Mock()
    primary.generate.return_value = "primary answer"
    groq_init = Mock(side_effect=AssertionError("Groq must remain lazy"))
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", groq_init)
    subject = LLMManager()
    assert subject.generate("prompt") == "primary answer"
    assert primary.generate.call_count == 1
    assert groq_init.call_count == 0


def test_three_gemini_failures_reach_groq_and_return_its_result(monkeypatch, caplog):
    primary = Mock()
    primary.generate.side_effect = [TimeoutError("timeout")] * 3
    fallback = Mock()
    fallback.generate.return_value = "groq answer"
    groq_init = Mock(return_value=fallback)
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", groq_init)
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    subject = LLMManager()
    with caplog.at_level(logging.INFO):
        result = subject.generate("prompt")
    assert result == "groq answer"
    assert primary.generate.call_count == 3
    assert groq_init.call_count == 1
    assert fallback.generate.call_count == 1
    assert "Provider fallback started" in caplog.text
    assert "Groq generation started stage=generation attempt=1" in caplog.text
    assert "Groq generation succeeded stage=generation attempt=1 elapsed_ms=" in caplog.text


def test_groq_initialization_failure_is_logged_and_chained(monkeypatch, caplog):
    primary = Mock()
    primary.generate.side_effect = [TimeoutError("timeout")] * 3
    init_error = RuntimeError("api_key=sk-abcdefghijklmnopqrstuvwxyz")
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    groq_init = Mock(side_effect=init_error)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", groq_init)
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    subject = LLMManager()
    with caplog.at_level(logging.ERROR), pytest.raises(RuntimeError, match="could not be initialized") as raised:
        subject.generate("prompt")
    assert primary.generate.call_count == 3
    assert groq_init.call_count == 1
    assert raised.value.__cause__ is init_error
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in caplog.text


def test_groq_generation_failure_is_logged_and_chained(monkeypatch, caplog):
    primary = Mock()
    primary.generate.side_effect = [TimeoutError("timeout")] * 3
    fallback = Mock()
    groq_error = RuntimeError("authorization: Bearer super-secret-token")
    fallback.generate.side_effect = groq_error
    monkeypatch.setattr("app.generation.llm_manager.GeminiLLM", lambda: primary)
    monkeypatch.setattr("app.generation.llm_manager.GroqLLM", lambda: fallback)
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    subject = LLMManager()
    with caplog.at_level(logging.INFO), pytest.raises(RuntimeError):
        subject.generate("prompt")
    assert primary.generate.call_count == 3
    assert fallback.generate.call_count == 1
    assert "Groq generation started stage=generation attempt=1" in caplog.text
    assert "Groq generation failed stage=generation attempt=1 elapsed_ms=" in caplog.text
    assert "super-secret-token" not in caplog.text


def test_groq_failure_and_both_provider_failure_are_logged(caplog, monkeypatch):
    subject = manager(RuntimeError("Gemini unavailable"), RuntimeError("api_key=sk-abcdefghijklmnopqrstuvwxyz"))
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    with caplog.at_level(logging.WARNING), pytest.raises(RuntimeError, match="Both Gemini and Groq") as raised:
        subject.generate("prompt")
    assert "provider=Groq" in caplog.text
    assert "Provider retries exhausted provider=Groq" in caplog.text
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in caplog.text
    assert isinstance(raised.value.__cause__, RuntimeError)
    assert any("Gemini final failure" in note for note in raised.value.__notes__)


def test_route_exception_logs_traceback_but_returns_generic_error(client, monkeypatch, caplog):
    def fail_factory():
        raise RuntimeError("password=hunter2")
    monkeypatch.setattr("app.generation.rag_pipeline.RAGPipeline", fail_factory)
    with caplog.at_level(logging.ERROR):
        response = client.post("/api/ask", json={"question": "A question"})
    assert response.status_code == 502
    assert response.json()["detail"] == "Question answering failed."
    assert "hunter2" not in caplog.text
    assert "RuntimeError" in caplog.text
    assert "Traceback" in caplog.text
    assert "request_id=" in caplog.text
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"


def test_route_serializes_mocked_rag_response_and_logs_completion(client, monkeypatch, caplog):
    class FakePipeline:
        def ask(self, question):
            return {"question": question, "answer": "Answer", "generated_answer": "Generated",
                    "status": "ABSTAINED", "retrieved_chunks": [{"chunk_id": "c1", "text": "evidence"}],
                    "verification_results": [{"evidence": [{"chunk_id": "c1"}]}],
                    "claims": ["claim"], "abstention": {"abstain": True, "reason": "uncertain"}}
        def close(self):
            pass
    monkeypatch.setattr("app.generation.rag_pipeline.RAGPipeline", FakePipeline)
    with caplog.at_level(logging.INFO):
        response = client.post("/api/ask", json={"question": "A question"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ABSTAINED"
    assert body["answer"] == "Answer"
    assert body["generated_answer"] == "Generated"
    assert body["retrieved_evidence"] == [{
        "chunk_id": "c1", "document_id": None, "source": None,
        "page_number": None, "text": "evidence", "rerank_score": None,
    }]
    assert body["citations"] == [{"chunk_id": "c1"}]
    assert body["claims"] == ["claim"]
    assert body["verification_results"][0]["evidence"][0]["chunk_id"] == "c1"
    assert body["abstention"]["abstain"] is True
    assert "/api/ask completed request_id=" in caplog.text


def test_injection_disabled_by_default(monkeypatch):
    monkeypatch.delenv("RESEARCHAI_INJECT_GEMINI_TIMEOUTS", raising=False)
    monkeypatch.delenv("RESEARCHAI_ENV", raising=False)
    injection._reset_for_tests()
    injection.maybe_raise_gemini_timeout()


def test_production_mode_rejects_injection(monkeypatch):
    monkeypatch.setenv("RESEARCHAI_INJECT_GEMINI_TIMEOUTS", "1")
    monkeypatch.setenv("RESEARCHAI_ENV", "production")
    injection._reset_for_tests()
    with pytest.raises(RuntimeError, match="refused outside local/test mode"):
        injection.maybe_raise_gemini_timeout()


def test_local_injection_retries_then_calls_real_groq_method_with_mock(monkeypatch):
    monkeypatch.setenv("RESEARCHAI_INJECT_GEMINI_TIMEOUTS", "1")
    monkeypatch.setenv("RESEARCHAI_ENV", "development")
    injection._reset_for_tests()
    gemini = GeminiLLM.__new__(GeminiLLM)
    gemini.client = Mock()
    subject = LLMManager.__new__(LLMManager)
    subject.primary = gemini
    fallback = Mock()
    fallback.generate.return_value = "groq response"
    subject.fallback = fallback
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    assert subject.generate("prompt") == "groq response"
    assert gemini.client.interactions.create.call_count == 0
    assert fallback.generate.call_count == 1
    assert subject.is_retryable(TimeoutError("timeout"))


def test_injection_does_not_affect_groq_or_log_secrets(monkeypatch, caplog):
    monkeypatch.setenv("RESEARCHAI_INJECT_GEMINI_TIMEOUTS", "1")
    monkeypatch.setenv("RESEARCHAI_ENV", "test")
    injection._reset_for_tests()
    gemini = GeminiLLM.__new__(GeminiLLM)
    gemini.client = Mock()
    fallback = Mock()
    fallback.generate.return_value = "groq response"
    subject = LLMManager.__new__(LLMManager)
    subject.primary = gemini
    subject.fallback = fallback
    monkeypatch.setattr("app.generation.llm_manager.time.sleep", lambda _: None)
    with caplog.at_level(logging.WARNING):
        assert subject.generate("prompt") == "groq response"
    assert "GROQ_API_KEY" not in caplog.text
    assert "groq response" not in caplog.text
    assert fallback.generate.call_count == 1
