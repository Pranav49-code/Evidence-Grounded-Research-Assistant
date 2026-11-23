from sentence_transformers import CrossEncoder


class CrossEncoderReranker:

    def __init__(self):
        self.model = CrossEncoder(
            "cross-encoder/ms-marco-MiniLM-L6-v2",
            device="cpu"
        )

    def rerank(
        self,
        query: str,
        documents: list[dict],
        top_k: int = 5
    ) -> list[dict]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        if not documents:
            return []

        # Create query-document pairs
        pairs = [
            (query, document["text"])
            for document in documents
        ]

        # Predict relevance scores
        scores = self.model.predict(
            pairs,
            batch_size=8,
            show_progress_bar=True
        )

        # Attach scores to documents
        reranked_documents = []

        for document, score in zip(documents, scores):
            result = document.copy()
            result["rerank_score"] = float(score)
            reranked_documents.append(result)

        # Sort by Cross-Encoder relevance score
        reranked_documents.sort(
            key=lambda item: item["rerank_score"],
            reverse=True
        )

        return reranked_documents[:top_k]
