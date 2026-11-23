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
        bm25_limit: int = 5
    ) -> list[dict]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        # 1. Dense retrieval
        query_embedding = self.embedding_model.encode([query])[0]

        dense_results = self.vector_store.search(
            query_embedding,
            limit=dense_limit
        )

        # 2. BM25 retrieval
        bm25_results = self.bm25_retriever.search(
            query,
            limit=bm25_limit
        )

        # 3. Initialize fused results
        fused_results = {}

        # 4. Add dense retrieval rankings
        for rank, result in enumerate(dense_results, start=1):

            chunk = result.payload
            chunk_id = chunk["chunk_id"]

            if chunk_id not in fused_results:
                fused_results[chunk_id] = {
                    **chunk,
                    "dense_rank": None,
                    "bm25_rank": None,
                    "dense_score": None,
                    "bm25_score": None,
                    "rrf_score": 0.0
                }

            fused_results[chunk_id]["dense_rank"] = rank
            fused_results[chunk_id]["dense_score"] = float(result.score)

            fused_results[chunk_id]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )

        # 5. Add BM25 rankings
        for rank, result in enumerate(bm25_results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id not in fused_results:
                fused_results[chunk_id] = {
                    key: value
                    for key, value in result.items()
                    if key != "score"
                }

                fused_results[chunk_id].update({
                    "dense_rank": None,
                    "bm25_rank": None,
                    "dense_score": None,
                    "bm25_score": None,
                    "rrf_score": 0.0
                })

            fused_results[chunk_id]["bm25_rank"] = rank
            fused_results[chunk_id]["bm25_score"] = result["score"]

            fused_results[chunk_id]["rrf_score"] += (
                1 / (self.rrf_k + rank)
            )

        # 6. Sort by combined RRF score
        ranked_results = sorted(
            fused_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        return ranked_results[:limit]
