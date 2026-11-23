from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel


# Step 1: Ingest the research paper
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")

print("Total chunks:", len(chunks))


# Step 2: Extract text from each chunk
texts = [chunk["text"] for chunk in chunks]


# Step 3: Load the embedding model
embedding_model = TextEmbeddingModel()


# Step 4: Generate embeddings
embeddings = embedding_model.encode(texts)


# Step 5: Display results
print("\nEmbedding generation successful!")
print("Number of chunks:", len(chunks))
print("Embedding shape:", embeddings.shape)
print("Embedding dimensions:", embedding_model.get_embedding_dimension())

print("\nFirst chunk ID:", chunks[0]["chunk_id"])
print("First embedding (first 10 values):")
print(embeddings[0][:10])
