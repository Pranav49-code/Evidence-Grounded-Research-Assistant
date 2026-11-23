from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore


# 1. Ingest the research paper
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

print("Total chunks:", len(chunks))


# 2. Generate embeddings
embedding_model = TextEmbeddingModel()

texts = [chunk["text"] for chunk in chunks]
embeddings = embedding_model.encode(texts)


# 3. Initialize Qdrant
vector_store = VectorStore()


try:
    # 4. Store chunks and embeddings
    vector_store.add_chunks(chunks, embeddings)

    print("\nStorage successful!")
    print("Stored points:", vector_store.count_chunks())

    # 5. Test semantic search
    question = "Which machine learning algorithms are used to detect fake news?"

    query_embedding = embedding_model.encode([question])[0]

    results = vector_store.search(query_embedding, limit=3)

    print("\nSearch question:", question)
    print("\nTop 3 retrieved passages:")

    for result in results:
        print("\nScore:", round(result.score, 4))
        print("Source:", result.payload["source"])
        print("Page:", result.payload["page_number"])
        print("Text:", result.payload["text"][:400])

finally:
    vector_store.close()
