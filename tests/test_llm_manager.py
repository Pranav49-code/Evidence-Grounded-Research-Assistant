
from unittest.mock import patch

from app.generation.llm_manager import LLMManager


manager = LLMManager()

# Simulate Gemini being temporarily unavailable
with patch.object(
    manager.primary,
    "generate",
    side_effect=RuntimeError("503 service_unavailable")
) as gemini_mock:

    # Simulate a successful Groq response
    with patch.object(
        manager.fallback,
        "generate",
        return_value='["Naive Bayes is used for fake news detection."]'
    ) as groq_mock:

        # Avoid waiting during the simulated retries
        with patch("app.generation.llm_manager.time.sleep"):

            response = manager.generate(
                "Extract factual claims from this statement."
            )

        print("\nFinal response:")
        print(response)

        print("\nGemini calls:", gemini_mock.call_count)
        print("Groq calls:", groq_mock.call_count)

        assert gemini_mock.call_count == 3
        assert groq_mock.call_count == 1

        print("\nFallback test passed!")
