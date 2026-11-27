
import json
import re

from app.generation.llm_manager import LLMManager


class ClaimExtractor:

    def __init__(self, llm=None):
        self.llm = llm if llm is not None else LLMManager()

    def extract_claims(self, answer: str) -> list[str]:

        if not answer or not answer.strip():
            return []

        prompt = f"""
You are a factual claim extraction system.

Extract up to 8 distinct factual claims from the answer.

Rules:
1. Extract only meaningful factual claims.
2. Split compound statements into individual claims.
3. Preserve numbers, names, and technical terms.
4. Do not include citation markers or source descriptions.
5. Do not create claims from citation labels.
6. Remove repeated or semantically duplicate claims.
7. Do not add new information.
8. Do not verify or judge claims.
9. Return ONLY a valid JSON array of strings.
10. Return at most 8 claims.
11. If there are no factual claims, return [].

ANSWER:
{answer}
"""

        response = self.llm.generate(prompt).strip()

        response = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            response,
            flags=re.IGNORECASE
        ).strip()

        try:
            claims = json.loads(response)

        except json.JSONDecodeError as error:
            raise ValueError(
                f"Could not parse claim extraction response: {response}"
            ) from error

        if not isinstance(claims, list):
            raise ValueError("Expected a JSON list of claims")

        if not all(isinstance(claim, str) for claim in claims):
            raise ValueError("Every claim must be a string")

        unique_claims = []
        seen = set()

        for claim in claims:

            claim = claim.strip()

            # Remove source/page citation markers.
            claim = re.sub(
                r"\s*\[Source:.*?Page:\s*\d+\]",
                "",
                claim,
                flags=re.IGNORECASE
            ).strip()

            # Ignore empty claims.
            if not claim:
                continue

            # Remove duplicate claims.
            normalized = claim.casefold()

            if normalized not in seen:
                seen.add(normalized)
                unique_claims.append(claim)

        return unique_claims[:8]
