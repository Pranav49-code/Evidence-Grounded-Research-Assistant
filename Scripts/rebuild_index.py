import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore


PDF_PATH = "data/raw/Fake news 3 ..pdf"
COLLECTION_NAME = "research_papers_v2"


def rebuild_index():
    print("\n1. Ingesting PDF...")
    chunks = ingest_pdf(PDF_PATH)
    print(f"   Generated {len(chunks)} chunks.")

    if not chunks:
        raise ValueError("No chunks were generated.")

    print("\n2. Loading embedding model...")
    embedding_model = TextEmbeddingModel()

    dimension = embedding_model.get_embedding_dimension()
    print(f"   Embedding dimension: {dimension}")

    print("\n3. Generating embeddings...")
    texts = [chunk["text"] for chunk in chunks]
    embeddings = embedding_model.encode(texts)

    print(f"   Generated embeddings: {embeddings.shape}")

    print("\n4. Connecting to new Qdrant collection...")
    store = VectorStore(
        collection_name=COLLECTION_NAME,
        vector_size=dimension
    )

    try:
        existing_count = store.count_chunks()

        if existing_count > 0:
            raise RuntimeError(
                f"{COLLECTION_NAME} already contains "
                f"{existing_count} points. Refusing to add duplicates."
            )

        print("\n5. Inserting chunks into Qdrant...")
        store.add_chunks(chunks, embeddings)

        final_count = store.count_chunks()

        print("\n6. Verification")
        print(f"   Expected chunks: {len(chunks)}")
        print(f"   Stored chunks:   {final_count}")

        if final_count != len(chunks):
            raise RuntimeError("Qdrant chunk count does not match!")

        print("\nSUCCESS: New vector index created.")

    finally:
        store.close()


if __name__ == "__main__":
    rebuild_index()
