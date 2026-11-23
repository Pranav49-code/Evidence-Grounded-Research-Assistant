
class AbstentionController:

    def __init__(self):
        pass

    def should_abstain(
        self,
        retrieved_chunks: list[dict],
        verification_results: list[dict]
    ) -> dict:

        # Case 1: No evidence retrieved
        if not retrieved_chunks:
            return {
                "abstain": True,
                "reason": "No relevant research evidence was retrieved."
            }

        # Case 2: No claims could be verified
        if not verification_results:
            return {
                "abstain": True,
                "reason": "No claims were available for verification."
            }

        # Count verification verdicts
        verdicts = [
            result.get("verdict")
            for result in verification_results
        ]

        supported = verdicts.count("SUPPORTED")
        contradicted = verdicts.count("CONTRADICTED")
        insufficient = verdicts.count("NOT_ENOUGH_EVIDENCE")

        # Case 3: No claim is supported
        if supported == 0:
            return {
                "abstain": True,
                "reason": (
                    "None of the generated claims could be "
                    "supported by the retrieved research evidence."
                )
            }

        # Case 4: Some claims are contradicted
        if contradicted > 0:
            return {
                "abstain": True,
                "reason": (
                    f"{contradicted} claim(s) conflict with "
                    "the retrieved research evidence."
                )
            }

        # Case 5: Some claims lack sufficient evidence
        if insufficient > 0:
            return {
                "abstain": True,
                "reason": (
                    f"{insufficient} claim(s) lack sufficient "
                    "supporting evidence."
                )
            }

        # All claims are supported
        return {
            "abstain": False,
            "reason": "All generated claims are supported by the retrieved evidence."
        }
