"""
Check the 10 candidates passed to reranker for Q003 and their exact scores.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker

QUERY = "Which performance metrics are used to compare the fake news detection models?"
GOLD_CHUNK_IDS = ["Fake news 3 ..pdf_p1_c1", "Fake news 3 ..pdf_p5_c2"]
PDF_PATH = "data/raw/Fake news 3 ..pdf"
COLLECTION_NAME = "research_papers_v2"

chunks = ingest_pdf(PDF_PATH)
embedding_model = TextEmbeddingModel()
vector_store = VectorStore(collection_name=COLLECTION_NAME)
bm25 = BM25Retriever(chunks)
hybrid = HybridRetriever(embedding_model, vector_store, bm25)
reranker = CrossEncoderReranker()

# Hybrid with candidate_k = 10
candidates = hybrid.search(QUERY, limit=10, dense_limit=10, bm25_limit=10)
print("=== TOP 10 HYBRID CANDIDATES ===")
for r, c in enumerate(candidates, 1):
    cid = c["chunk_id"]
    is_gold = " <-- GOLD" if cid in GOLD_CHUNK_IDS else ""
    print(f"{r:2d}. {cid:30s} rrf={c['rrf_score']:.5f} dense_rank={c.get('dense_rank')} bm25_rank={c.get('bm25_rank')}{is_gold}")

# Now rerank these 10 candidates
pairs = [(QUERY, doc["text"]) for doc in candidates]
scores = reranker.model.predict(pairs)
for doc, sc in zip(candidates, scores):
    doc["rerank_score"] = float(sc)

reranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
print("\n=== RERANKED RESULTS (ALL 10 CANDIDATES) ===")
for r, c in enumerate(reranked, 1):
    cid = c["chunk_id"]
    is_gold = " <-- GOLD" if cid in GOLD_CHUNK_IDS else ""
    print(f"{r:2d}. {cid:30s} rerank_score={c['rerank_score']:.4f} (hybrid_rank was {candidates.index(c)+1}){is_gold}")

vector_store.close()
