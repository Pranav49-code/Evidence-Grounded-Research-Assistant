import re
from rank_bm25 import BM25Okapi


class BM25Retriever:

    def __init__(self, chunks: list[dict]):
        if not chunks:
            raise ValueError("Cannot initialize BM25 with empty chunks")

        self.chunks = chunks

        # Tokenize every chunk to build the BM25 index
        self.tokenized_corpus = [
            self._tokenize(chunk["text"])
            for chunk in chunks
        ]

        self.bm25 = BM25Okapi(self.tokenized_corpus)

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"\b[a-zA-Z0-9]+\b", text.lower())

    def search(self, query: str, limit: int = 5) -> list[dict]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if limit <= 0:
            raise ValueError("Limit must be greater than zero")

        tokenized_query = self._tokenize(query)

        scores = self.bm25.get_scores(tokenized_query)

        # Rank chunks by BM25 score, highest first
        ranked_indices = scores.argsort()[::-1][:limit]

        results = []

        for index in ranked_indices:
            if scores[index] <= 0:
                continue

            result = self.chunks[index].copy()
            result["score"] = float(scores[index])
            results.append(result)

        return results