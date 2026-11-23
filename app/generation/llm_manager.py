import time
import re

from app.generation.llm import GeminiLLM
from app.generation.groq_llm import GroqLLM


class LLMManager:

    def __init__(self):
        self.primary = GeminiLLM()
        self.fallback = GroqLLM()

    @staticmethod
    def is_retryable(error):

        status = getattr(error, "status_code", None)
        code = getattr(error, "code", None)

        message = str(error).lower()

        retryable_statuses = [408, 429, 500, 502, 503, 504]

        return (
            status in retryable_statuses
            or code in retryable_statuses
            or any(term in message for term in [
                "service_unavailable",
                "high demand",
                "resource_exhausted",
                "rate limit",
                "rate_limit_exceeded",
                "too many requests",
                "timeout",
                "temporarily unavailable",
                "connection"
            ])
        )

    @staticmethod
    def get_retry_delay(error, attempt):

        # Use the retry-after duration if the provider supplies it.
        retry_after = getattr(error, "retry_after", None)

        if retry_after is not None:
            try:
                return min(float(retry_after), 30)
            except (TypeError, ValueError):
                pass

        # Check common rate-limit message formats.
        match = re.search(
            r"try again in ([0-9.]+)s",
            str(error).lower()
        )

        if match:
            return min(float(match.group(1)), 30)

        return min(2 ** attempt, 8)

    def generate(self, prompt: str) -> str:

        # Provider 1: Gemini
        for attempt in range(3):

            try:
                print("Using Gemini...")
                return self.primary.generate(prompt)

            except Exception as error:

                if not self.is_retryable(error):
                    raise

                if attempt < 2:
                    wait_time = self.get_retry_delay(
                        error,
                        attempt
                    )

                    print(
                        f"Gemini unavailable. "
                        f"Retrying in {wait_time:.1f} seconds..."
                    )

                    time.sleep(wait_time)

        # Provider 2: Groq
        print("Switching to Groq fallback...")

        for attempt in range(3):

            try:
                print("Using Groq...")
                return self.fallback.generate(prompt)

            except Exception as error:

                if not self.is_retryable(error):
                    raise

                if attempt < 2:
                    wait_time = self.get_retry_delay(
                        error,
                        attempt
                    )

                    print(
                        f"Groq temporarily unavailable. "
                        f"Retrying in {wait_time:.1f} seconds..."
                    )

                    time.sleep(wait_time)

        raise RuntimeError(
            "Both Gemini and Groq failed after their retry attempts."
        )