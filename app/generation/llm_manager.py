import time
import re
import logging
import time

from app.generation.llm import GeminiLLM
from app.generation.groq_llm import GroqLLM
from app.core.safe_logging import sanitize_log_text

logger = logging.getLogger(__name__)


class LLMManager:

    def __init__(self):
        self.primary = GeminiLLM()
        self.fallback = None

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
        last_gemini_error = None
        last_groq_error = None

        # Provider 1: Gemini
        for attempt in range(3):

            try:
                return self.primary.generate(prompt)

            except Exception as error:
                last_gemini_error = error
                logger.warning("Provider failure provider=Gemini stage=generation attempt=%d exception=%s message=%s", attempt + 1, type(error).__name__, sanitize_log_text(error))

                if not self.is_retryable(error):
                    raise

                # Quota and rate limits are unlikely to clear during this request.
                # Switch providers immediately instead of keeping the user waiting
                # through exponential retries against a capped Gemini account.
                if (
                    getattr(error, "status_code", None) == 429
                    or getattr(error, "code", None) == 429
                    or "too_many_requests" in str(error).lower()
                    or "rate limit exceeded" in str(error).lower()
                ):
                    logger.info("Gemini rate limit reached; starting Groq fallback immediately")
                    break

                if attempt < 2:
                    wait_time = self.get_retry_delay(
                        error,
                        attempt
                    )

                    logger.info("Provider retry provider=Gemini attempt=%d delay_seconds=%.1f", attempt + 2, wait_time)

                    time.sleep(wait_time)

        # Provider 2: Groq
        logger.warning("Gemini unavailable; starting Groq fallback stage=generation")
        logger.warning("Provider fallback started primary=Gemini fallback=Groq stage=generation")

        if self.fallback is None:
            logger.info("Groq fallback initialization started stage=provider_initialization")
            try:
                self.fallback = GroqLLM()
                logger.info("Provider client initialized provider=Groq stage=fallback")
            except Exception as error:
                logger.error(
                    "Provider client initialization failed provider=Groq stage=fallback exception=%s message=%s",
                    type(error).__name__, sanitize_log_text(error),
                )
                failure = RuntimeError("Groq fallback could not be initialized.")
                if last_gemini_error is not None:
                    failure.add_note(
                        "Gemini final failure: "
                        f"{type(last_gemini_error).__name__}: {sanitize_log_text(last_gemini_error)}"
                    )
                raise failure from error

        for attempt in range(3):

            started = time.monotonic()
            logger.info("Groq generation started stage=generation attempt=%d", attempt + 1)
            try:
                result = self.fallback.generate(prompt)
                logger.info("Groq generation succeeded stage=generation attempt=%d elapsed_ms=%d", attempt + 1, int((time.monotonic()-started)*1000))
                return result

            except Exception as error:
                last_groq_error = error
                logger.warning("Groq generation failed stage=generation attempt=%d elapsed_ms=%d exception=%s message=%s", attempt + 1, int((time.monotonic()-started)*1000), type(error).__name__, sanitize_log_text(error))

                if not self.is_retryable(error):
                    raise

                if attempt < 2:
                    wait_time = self.get_retry_delay(
                        error,
                        attempt
                    )

                    logger.info("Provider retry provider=Groq attempt=%d delay_seconds=%.1f", attempt + 2, wait_time)

                    time.sleep(wait_time)

        logger.error("Provider retries exhausted provider=Groq stage=generation attempts=3")
        failure = RuntimeError("Both Gemini and Groq failed after their retry attempts.")
        if last_gemini_error is not None:
            failure.add_note(
                "Gemini final failure: "
                f"{type(last_gemini_error).__name__}: {sanitize_log_text(last_gemini_error)}"
            )
        raise failure from last_groq_error
