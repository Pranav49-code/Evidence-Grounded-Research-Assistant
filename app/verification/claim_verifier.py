
import json
import re

from app.generation.llm_manager import LLMManager


class ClaimVerifier:

    def __init__(self, llm=None):
        self.llm = llm if llm is not None else LLMManager()

    def verify_claims(
        self,
        claims: list[str],
        evidence_by_claim: dict[str, list[dict]]
    ) -> list[dict]:

        if not claims:
            return []

        allowed_verdicts = {
            "SUPPORTED",
            "CONTRADICTED",
            "NOT_ENOUGH_EVIDENCE"
        }

        # Build a compact evidence section for every claim.
        claim_sections = []

        for index, claim in enumerate(claims, start=1):

            evidence_chunks = evidence_by_claim.get(claim, [])

            evidence_text = ""

            for chunk in evidence_chunks[:2]:

                evidence_text += (
                    f"\nChunk ID: {chunk.get('chunk_id')}\n"
                    f"Source: {chunk.get('source', 'Unknown')}\n"
                    f"Page: {chunk.get('page_number', 'Unknown')}\n"
                    f"Text: {chunk.get('text', '')[:700]}\n"
                )

            claim_sections.append(
                f"""
CLAIM {index}:
{claim}

AVAILABLE EVIDENCE:
{evidence_text if evidence_text else "No evidence available."}
"""
            )

        prompt = f"""
You are a strict research claim verification system.

Verify EACH claim independently using ONLY its
corresponding research evidence.

{chr(10).join(claim_sections)}

Possible verdicts:

SUPPORTED:
Evidence directly supports the claim.

CONTRADICTED:
Evidence directly conflicts with the claim.

NOT_ENOUGH_EVIDENCE:
Evidence is insufficient to establish the claim.

Rules:
1. Do not use external knowledge.
2. Do not assume unstated information.
3. Verify every claim independently.
4. Numerical values must match the evidence.
5. Cite only chunk IDs supplied for that particular claim.
6. SUPPORTED and CONTRADICTED require evidence citations.
7. NOT_ENOUGH_EVIDENCE must have an empty evidence list.
8. Return exactly one result for every claim.
9. Preserve the original claim text.

Return ONLY a valid JSON array in this structure:

[
    {{
        "claim": "Original claim",
        "verdict": "SUPPORTED",
        "explanation": "Explanation based on evidence.",
        "evidence": [
            {{"chunk_id": "actual chunk ID"}}
        ]
    }}
]
"""

        response = self.llm.generate(prompt).strip()

        response = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            response
        ).strip()

        try:
            results = json.loads(response)

        except json.JSONDecodeError as error:
            raise ValueError(
                f"Could not parse batch verification response: {response}"
            ) from error

        if not isinstance(results, list):
            raise ValueError("Expected a JSON array of verification results.")

        if len(results) != len(claims):
            raise ValueError(
                "Verifier did not return exactly one result per claim."
            )

        verified_results = []

        for index, result in enumerate(results):

            if not isinstance(result, dict):
                raise ValueError("Invalid verification result.")

            claim = claims[index]

            # The model must preserve the original claim.
            if result.get("claim") != claim:
                raise ValueError("Verifier changed the original claim.")

            verdict = result.get("verdict")

            if verdict not in allowed_verdicts:
                raise ValueError("Invalid verification verdict.")

            explanation = result.get("explanation")

            if not isinstance(explanation, str) or not explanation.strip():
                raise ValueError("Invalid verification explanation.")

            returned_evidence = result.get("evidence")

            if not isinstance(returned_evidence, list):
                raise ValueError("Invalid evidence list.")

            # Only evidence supplied for this specific claim is valid.
            valid_chunks = {
                chunk["chunk_id"]: chunk
                for chunk in evidence_by_claim.get(claim, [])
                if chunk.get("chunk_id")
            }

            verified_evidence = []
            seen_ids = set()

            for item in returned_evidence:

                if not isinstance(item, dict):
                    raise ValueError("Invalid evidence reference.")

                chunk_id = item.get("chunk_id")

                if chunk_id not in valid_chunks:
                    raise ValueError(
                        f"Unknown evidence ID for claim: {chunk_id}"
                    )

                if chunk_id in seen_ids:
                    continue

                actual_chunk = valid_chunks[chunk_id]

                citation = {
                    "chunk_id": chunk_id,
                    "source": actual_chunk.get("source"),
                    "page_number": actual_chunk.get("page_number")
                }
                if actual_chunk.get("document_id") is not None:
                    citation["document_id"] = actual_chunk["document_id"]
                verified_evidence.append(citation)

                seen_ids.add(chunk_id)

            if verdict in {"SUPPORTED", "CONTRADICTED"}:
                if not verified_evidence:
                    raise ValueError(
                        "Supported or contradicted claims must cite evidence."
                    )

            if verdict == "NOT_ENOUGH_EVIDENCE":
                verified_evidence = []

            verified_results.append({
                "claim": claim,
                "verdict": verdict,
                "explanation": explanation,
                "evidence": verified_evidence
            })

        return verified_results
