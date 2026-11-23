from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever


chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

embedding_model = TextEmbeddingModel()
vector_store = VectorStore()
bm25_retriever = BM25Retriever(chunks)

hybrid = HybridRetriever(
    embedding_model=embedding_model,
    vector_store=vector_store,
    bm25_retriever=bm25_retriever
)

try:
    question = "Which machine learning algorithms were used to detect fake news?"

    results = hybrid.search(question, limit=5)

    print("\nHybrid Retrieval Results:")

    for result in results:
        print("\n-------------------------")
        print(f"Source: {result['source']}")
        print(f"Page: {result['page_number']}")
        print(f"Chunk ID: {result['chunk_id']}")
        print(f"Dense Rank: {result['dense_rank']}")
        print(f"BM25 Rank: {result['bm25_rank']}")
        print(f"Dense Score: {result['dense_score']}")
        print(f"BM25 Score: {result['bm25_score']}")
        print(f"RRF Score: {result['rrf_score']:.6f}")
        print(f"Text: {result['text']}")

finally:
    vector_store.close()
