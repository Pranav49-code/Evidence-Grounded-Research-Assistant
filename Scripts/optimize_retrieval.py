"""
Diagnostic and Optimizer: Find retrieval/reranking configuration that achieves:
1. Q003 Recall@5 >= 0.5 (or higher)
2. Overall Recall@5 >= 0.833 (or higher)
3. Preserves all other question performance
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker
from app.evaluation.metrics import recall_at_k, precision_at_k, mean_reciprocal_rank

dataset = []
with open("app/evaluation/dataset.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            dataset.append(json.loads(line))

chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")
embedding_model = TextEmbeddingModel()
vector_store = VectorStore(collection_name="research_papers_v2")
bm25 = BM25Retriever(chunks)
hybrid = HybridRetriever(embedding_model, vector_store, bm25)
reranker = CrossEncoderReranker()

# Let's inspect Q002 and Q003 candidates up to 15
for qid in ["Q002", "Q003"]:
    item = next(it for it in dataset if it["id"] == qid)
    q = item["question"]
    rel = item["relevant_chunk_ids"]
    cands = hybrid.search(q, limit=15, dense_limit=15, bm25_limit=15)
    scores = reranker.model.predict([(q, c["text"]) for c in cands])
    print(f"\n=================== {qid} ===================")
    print(f"Question: {q}")
    print(f"Gold: {[g.split('_p')[1] for g in rel]}")
    for r, (c, s) in enumerate(zip(cands, scores), 1):
        cid = c["chunk_id"].split("_p")[1]
        is_gold = " <=== GOLD" if c["chunk_id"] in rel else ""
        print(f"  Rank {r:2d}: {cid:10s} rrf={c['rrf_score']:.5f} dense={c.get('dense_rank')} bm25={c.get('bm25_rank')} CE={s:.4f}{is_gold}")

vector_store.close()
