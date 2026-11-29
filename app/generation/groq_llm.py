
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()


class GroqLLM:

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("GROQ_API_KEY not found")

        self.model_name = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        )

        self.client = Groq(
    api_key=api_key,
    timeout=20.0,
    max_retries=0
)

    def generate(self, prompt: str) -> str:

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_completion_tokens=2048,
            reasoning_effort="low",
        )

        content = response.choices[0].message.content
        if not content or not content.strip():
            raise RuntimeError("Groq returned no response text.")
        return content
