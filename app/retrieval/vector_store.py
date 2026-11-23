from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)


class VectorStore:

    def __init__(
        self,
        storage_path: str = "data/qdrant_storage",
        collection_name: str = "research_papers",
        vector_size: int = 384
    ):
        self.collection_name = collection_name

        # Create the storage directory if it doesn't exist
        Path(storage_path).mkdir(parents=True, exist_ok=True)

        # Open persistent local Qdrant storage
        self.client = QdrantClient(path=storage_path)

        # Create the collection if it doesn't already exist
        if not self.client.collection_exists(collection_name):
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                )
            )

    def add_chunks(self, chunks: list[dict], embeddings):
        """
        Store text chunks and their corresponding embeddings.
        """

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Number of chunks must match number of embeddings"
            )

        points = []

        for chunk, embedding in zip(chunks, embeddings):

            # Generate a stable UUID from the chunk ID
            point_id = str(
                uuid5(NAMESPACE_URL, chunk["chunk_id"])
            )

            # Store the vector and its associated information
            point = PointStruct(
                id=point_id,
                vector=embedding.tolist(),
                payload={
                    "chunk_id": chunk["chunk_id"],
                    "source": chunk["source"],
                    "page_number": chunk["page_number"],
                    "chunk_index": chunk["chunk_index"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"]
                }
            )

            points.append(point)

        # Insert or update all points
        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True
        )

    def count_chunks(self) -> int:
        """
        Return the exact number of stored points.
        """

        result = self.client.count(
            collection_name=self.collection_name,
            exact=True
        )

        return result.count

    def search(self, query_vector, limit: int = 5):
        """
        Find the most similar stored chunks.
        """

        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector.tolist(),
            limit=limit,
            with_payload=True
        )

        return results.points

    def close(self):
        """Close the Qdrant client."""
        self.client.close()
