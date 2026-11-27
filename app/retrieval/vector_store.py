from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny,
)
from app.core.document_registry import LEGACY_PRODUCTION_POINT_COUNT, legacy_document_id

REQUIRED_CHUNK_FIELDS = {"chunk_id", "source", "page_number", "chunk_index", "text", "metadata"}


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
                    "metadata": chunk["metadata"],
                    **({"document_id": chunk["document_id"]}
                       if chunk.get("document_id") else {})
                }
            )

            points.append(point)

        # Insert or update all points
        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True
        )

    def delete_document_points(self, document_id: str):
        """Delete only points explicitly tagged with this document ID."""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(must=[FieldCondition(
                key="document_id", match=MatchValue(value=document_id)
            )]),
            wait=True,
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

    def load_chunk_payloads(self, page_size: int = 256) -> list[dict]:
        """Read all stored payloads without loading vectors; reject malformed or duplicate chunks."""
        if page_size <= 0:
            raise ValueError("page_size must be greater than zero")
        chunks = []
        seen = set()
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.collection_name,
                offset=offset,
                limit=page_size,
                with_payload=True,
                with_vectors=False,
            )
            for point in points:
                payload = point.payload
                if not isinstance(payload, dict) or not REQUIRED_CHUNK_FIELDS.issubset(payload):
                    raise ValueError(f"Malformed chunk payload at point {point.id}.")
                chunk_id = payload.get("chunk_id")
                if not isinstance(chunk_id, str) or not chunk_id.strip():
                    raise ValueError(f"Invalid chunk_id at point {point.id}.")
                if chunk_id in seen:
                    raise ValueError(f"Duplicate chunk_id in collection: {chunk_id}.")
                if not isinstance(payload.get("text"), str) or not isinstance(payload.get("metadata"), dict):
                    raise ValueError(f"Malformed text or metadata at point {point.id}.")
                if not isinstance(payload.get("page_number"), int) or not isinstance(payload.get("chunk_index"), int):
                    raise ValueError(f"Malformed page/index fields at point {point.id}.")
                seen.add(chunk_id)
                chunks.append(dict(payload))
            if offset is None:
                break
        return chunks

    def search(self, query_vector, limit: int = 5, document_ids=None):
        """
        Find the most similar stored chunks.
        """

        if document_ids is None:
            results = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector.tolist(),
                limit=limit,
                with_payload=True
            )
            return results.points

        selected = _normalize_document_ids(document_ids)
        if not selected:
            return []

        legacy_id = legacy_document_id()
        if self.collection_name == "research_papers" and legacy_id in selected:
            condition = FieldCondition(key="document_id", match=MatchValue(value=legacy_id))
            persisted_count = self.client.count(
                collection_name=self.collection_name,
                count_filter=Filter(must=[condition]),
                exact=True,
            ).count
            if persisted_count != LEGACY_PRODUCTION_POINT_COUNT:
                raise ValueError(
                    "Legacy document filtering is unavailable until all 38 legacy points have persisted document_id payloads."
                )

        if len(selected) == 1:
            match = MatchValue(value=selected[0])
        else:
            match = MatchAny(any=selected)
        payload_filter = Filter(must=[FieldCondition(key="document_id", match=match)])
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector.tolist(),
            limit=limit,
            with_payload=True,
            query_filter=payload_filter,
        )

        return results.points

    def close(self):
        """Close the Qdrant client."""
        self.client.close()


def _normalize_document_ids(document_ids) -> list[str]:
    if isinstance(document_ids, (str, bytes)):
        raise TypeError("document_ids must be a collection of strings, not a string.")
    try:
        values = list(document_ids)
    except TypeError as error:
        raise TypeError("document_ids must be None or a collection of strings.") from error
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError("document_ids must contain only non-empty strings.")
    return list(dict.fromkeys(values))
