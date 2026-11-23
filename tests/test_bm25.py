from app.ingestion.pipeline import ingest_pdf
from app.retrieval.bm25 import BM25Retriever


# Load and process the PDF
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

# Build BM25 index
retriever = BM25Retriever(chunks)

# Search
question = "Which machine learning algorithms were used to detect fake news?"

results = retriever.search(question, limit=3)

print("\nBM25 Search Results:")

for result in results:
    print("\n-------------------------")
    print(f"Score: {result['score']:.4f}")
    print(f"Source: {result['source']}")
    print(f"Page: {result['page_number']}")
    print(f"Chunk ID: {result['chunk_id']}")
    print(f"Text: {result['text']}")