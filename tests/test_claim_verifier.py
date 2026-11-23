
from app.verification.claim_verifier import ClaimVerifier
from app.ingestion.pipeline import ingest_pdf
from app.retrieval.bm25 import BM25Retriever

# Load research paper chunks
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

# Build BM25 index
retriever = BM25Retriever(chunks)

# Initialize verifier
verifier = ClaimVerifier()

claims = [
    "Naive Bayes has been used for fake news detection.",
    "SVM has been used for fake news detection.",
    "Random Forest has been used for fake news detection.",
    "Decision Trees achieved 94% accuracy in one study.",
    "Deep learning models achieved 99.99% accuracy in this research paper."
]

for claim in claims:

    # Retrieve only the 3 most relevant passages
    relevant_chunks = retriever.search(claim, limit=3)

    print("\n" + "=" * 60)
    print("CLAIM:", claim)
    print("Retrieved chunks:", len(relevant_chunks))

    result = verifier.verify_claim(claim, relevant_chunks)

    print("VERDICT:", result["verdict"])
    print("EXPLANATION:", result["explanation"])
    print("EVIDENCE:", result["evidence"])
