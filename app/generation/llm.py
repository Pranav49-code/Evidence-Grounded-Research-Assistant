
from google import genai
from google.genai import types

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL
from app.generation.local_failure_injection import maybe_raise_gemini_timeout


class GeminiLLM:

    def __init__(self):

        self.model_name = GEMINI_MODEL

        self.client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=20000,
                retry_options=types.HttpRetryOptions(
                    attempts=1
                )
            )
        )

    def generate(self, prompt: str) -> str:
        """
        Send a prompt to Gemini using the Interactions API.
        """

        maybe_raise_gemini_timeout()
        interaction = self.client.interactions.create(
            model=self.model_name,
            input=prompt
        )

        return interaction.output_text
