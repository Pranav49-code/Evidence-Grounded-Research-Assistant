class HybridRetriever:

    def __init__(
        self,
        embedding_model,
        vector_store,
        bm25_retriever,
        rrf_k: int = 60
    ):
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.bm25_retriever = bm25_retriever
        self.rrf_k = rrf_k

    def search(
        self,
        query: str,
        limit: int = 5,
        dense_limit: int = 5,
        bm25_limit: int = 5,
        document_ids=None,
    ) -> list[dict]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        # Snapshot one-shot iterables so both retrievers receive the same selection.
        # Leave strings untouched so the retrievers can reject invalid scalar input.
        selection = document_ids
        if document_ids is not None and not isinstance(document_ids, (str, bytes)):
            try:
                selection = tuple(document_ids)
            except TypeError:
                # Let the dense retriever report the invalid selection consistently.
                selection = document_ids
            if isinstance(selection, tuple) and not selection:
                return []

        # 1. Dense retrieval
        query_embedding = self.embedding_model.encode([query])[0]

        if document_ids is None:
            # Keep the baseline call signature and unfiltered behavior unchanged.
            dense_results = self.vector_store.search(
                query_embedding,
                limit=dense_limit
            )
        else:
            dense_results = self.vector_store.search(
                query_embedding,
                limit=dense_limit,
                document_ids=selection,
            )

        # 2. BM25 retrieval
        if document_ids is None:
            bm25_results = self.bm25_retriever.search(
                query,
                limit=bm25_limit
            )
        else:
            bm25_results = self.bm25_retriever.search(
                query,
                limit=bm25_limit,
                document_ids=selection,
            )

        # 3. Initialize fused results
        fused_results = {}

        # 4. Add dense retrieval rankings
        for rank, result in enumerate(dense_results, start=1):

            chunk = result.payload
            chunk_id = chunk["chunk_id"]
            identity = _candidate_identity(chunk)

            if identity not in fused_results:
                fused_results[identity] = {
                    **chunk,
                    "dense_rank": None,
                    "bm25_rank": None,
                    "dense_score": None,
                    "bm25_score": None,
                    "rrf_score": 0.0
                }

            fused_results[identity]["dense_rank"] = rank
            fused_results[identity]["dense_score"] = float(result.score)

            fused_results[identity]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )

        # 5. Add BM25 rankings
        for rank, result in enumerate(bm25_results, start=1):

            chunk_id = result["chunk_id"]
            identity = _candidate_identity(result)

            if identity not in fused_results:
                fused_results[identity] = {
                    key: value
                    for key, value in result.items()
                    if key != "score"
                }

                fused_results[identity].update({
                    "dense_rank": None,
                    "bm25_rank": None,
                    "dense_score": None,
                    "bm25_score": None,
                    "rrf_score": 0.0
                })

            fused_results[identity]["bm25_rank"] = rank
            fused_results[identity]["bm25_score"] = result["score"]

            fused_results[identity]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )

        # 6. Sort by combined RRF score
        ranked_results = sorted(
            fused_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        return ranked_results[:limit]


def _candidate_identity(chunk: dict):
    """Disambiguate chunk-ID collisions when document identity is available."""
    chunk_id = chunk["chunk_id"]
    document_id = chunk.get("document_id")
    if isinstance(document_id, str) and document_id.strip():
        return (document_id, chunk_id)
    # Preserve legacy chunk-ID deduplication for missing or malformed IDs.
    return chunk_id
