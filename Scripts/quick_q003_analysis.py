"""
Quick investigation script for Q003.
Runs offline without HF network retries.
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

# 1. Dense scores for ALL 36 chunks
query_emb = embedding_model.encode([QUERY])[0]
dense_all = vector_store.search(query_emb, limit=36)
print("=== DENSE RANKINGS (ALL) ===")
for r, hit in enumerate(dense_all, 1):
    cid = hit.payload["chunk_id"]
    is_gold = " <-- GOLD" if cid in GOLD_CHUNK_IDS else ""
    print(f"{r:2d}. {cid:30s} score={hit.score:.4f}{is_gold}")

# 2. BM25 scores for ALL 36 chunks
tokens = bm25._tokenize(QUERY)
scores = bm25.bm25.get_scores(tokens)
bm25_all = sorted([(chunks[i]["chunk_id"], float(scores[i])) for i in range(len(chunks))], key=lambda x: x[1], reverse=True)
print("\n=== BM25 RANKINGS (ALL) ===")
for r, (cid, sc) in enumerate(bm25_all, 1):
    is_gold = " <-- GOLD" if cid in GOLD_CHUNK_IDS else ""
    print(f"{r:2d}. {cid:30s} score={sc:.4f}{is_gold}")

# 3. CrossEncoder scores for ALL 36 chunks directly against QUERY!
ce_scores = reranker.model.predict([(QUERY, c["text"]) for c in chunks])
ce_all = sorted([(chunks[i]["chunk_id"], float(ce_scores[i])) for i in range(len(chunks))], key=lambda x: x[1], reverse=True)
print("\n=== CROSSENCODER SCORES (DIRECTLY ON ALL CHUNKS) ===")
for r, (cid, sc) in enumerate(ce_all, 1):
    is_gold = " <-- GOLD" if cid in GOLD_CHUNK_IDS else ""
    print(f"{r:2d}. {cid:30s} score={sc:.4f}{is_gold}")

vector_store.close()
