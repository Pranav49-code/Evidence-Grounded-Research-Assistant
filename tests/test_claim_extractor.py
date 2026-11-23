
from unittest.mock import MagicMock

from app.verification.claim_extractor import ClaimExtractor


def test_claim_extractor():

    extractor = ClaimExtractor()

    # Mock the LLM so no real API request is made.
    extractor.llm = MagicMock()

    extractor.llm.generate.return_value = """
    [
        "Logistic Regression is used for fake news detection.",
        "Naive Bayes is used for fake news detection.",
        "Logistic Regression is used for fake news detection.",
        "Support Vector Machines are used for fake news detection. [Source: paper.pdf, Page: 3]",
        "Decision Trees are used for fake news detection.",
        "Random Forest is used for fake news detection.",
        "BERT is used for fake news detection.",
        "LSTM is used for fake news detection.",
        "KNN is used for fake news detection.",
        "Extra claim that should be excluded."
    ]
    """

    claims = extractor.extract_claims(
        "Several machine learning algorithms have been used for fake news detection."
    )

    assert len(claims) == 8
    assert len(claims) == len(set(claims))

    assert not any("[Source:" in claim for claim in claims)

    assert "Logistic Regression is used for fake news detection." in claims

    print("Claim extractor test passed!")
    print("Extracted claims:", len(claims))

    for index, claim in enumerate(claims, start=1):
        print(f"{index}. {claim}")


if __name__ == "__main__":
    test_claim_extractor()
