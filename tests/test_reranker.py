
from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker


# Load document chunks
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

# Initialize retrieval components
embedding_model = TextEmbeddingModel()
vector_store = VectorStore()
bm25_retriever = BM25Retriever(chunks)

hybrid = HybridRetriever(
    embedding_model=embedding_model,
    vector_store=vector_store,
    bm25_retriever=bm25_retriever
)

# Initialize reranker
reranker = CrossEncoderReranker()

try:
    question = "Which machine learning algorithms were used to detect fake news?"

    # Retrieve 10 candidates using hybrid retrieval
    candidates = hybrid.search(
        question,
        limit=10,
        dense_limit=10,
        bm25_limit=10
    )

    print(f"\nHybrid candidates: {len(candidates)}")

    # Rerank candidates
    results = reranker.rerank(
        question,
        candidates,
        top_k=5
    )

    print("\nReranked Results:")

    for result in results:
        print("\n-------------------------")
        print(f"Source: {result['source']}")
        print(f"Page: {result['page_number']}")
        print(f"Chunk ID: {result['chunk_id']}")
        print(f"RRF Score: {result['rrf_score']:.6f}")
        print(f"Rerank Score: {result['rerank_score']:.4f}")
        print(f"Text: {result['text']}")

finally:
    vector_store.close()
