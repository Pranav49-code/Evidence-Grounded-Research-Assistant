
import json

from app.verification.claim_verifier import ClaimVerifier


def test_batch_verifier():

    verifier = ClaimVerifier()

    claims = [
        "Naive Bayes has been used for fake news detection.",
        "Decision trees achieved 94% accuracy."
    ]

    evidence_by_claim = {
        claims[0]: [
            {
                "chunk_id": "chunk_1",
                "source": "paper.pdf",
                "page_number": 1,
                "text": "Naive Bayes was used for fake news detection."
            }
        ],
        claims[1]: [
            {
                "chunk_id": "chunk_2",
                "source": "paper.pdf",
                "page_number": 2,
                "text": "The decision tree approach achieved 94% accuracy."
            }
        ]
    }

    # Mock LLM response. No real API calls.
    mock_response = [
        {
            "claim": claims[0],
            "verdict": "SUPPORTED",
            "explanation": "The evidence directly supports the claim.",
            "evidence": [
                {"chunk_id": "chunk_1"}
            ]
        },
        {
            "claim": claims[1],
            "verdict": "SUPPORTED",
            "explanation": "The evidence reports 94% accuracy.",
            "evidence": [
                {"chunk_id": "chunk_2"}
            ]
        }
    ]

    verifier.llm.generate = lambda prompt: json.dumps(mock_response)

    results = verifier.verify_claims(
        claims,
        evidence_by_claim
    )

    # Validate batch results
    assert len(results) == 2

    assert results[0]["verdict"] == "SUPPORTED"
    assert results[1]["verdict"] == "SUPPORTED"

    assert results[0]["evidence"][0]["chunk_id"] == "chunk_1"
    assert results[1]["evidence"][0]["chunk_id"] == "chunk_2"

    print("\nBatch verifier test passed!")
    print("Claims verified:", len(results))
    print("API calls: 0")


if __name__ == "__main__":
    test_batch_verifier()
