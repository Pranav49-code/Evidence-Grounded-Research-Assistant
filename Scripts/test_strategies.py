"""
Experimental testing script to test various retrieval/reranking strategies
across all 10 questions and measure:
Recall@5, Precision@5, MRR, and Q003 metrics.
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

def load_dataset(path):
    questions = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                questions.append(json.loads(line))
    return questions

dataset = load_dataset("app/evaluation/dataset.jsonl")
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")
embedding_model = TextEmbeddingModel()
vector_store = VectorStore(collection_name="research_papers_v2")
bm25 = BM25Retriever(chunks)
hybrid = HybridRetriever(embedding_model, vector_store, bm25)
reranker = CrossEncoderReranker()

def evaluate_strategy(name, get_top_k_fn):
    results = []
    for item in dataset:
        q = item["question"]
        rel = item["relevant_chunk_ids"]
        top_chunks = get_top_k_fn(q)
        rec = recall_at_k(top_chunks, rel, k=5)
        prec = precision_at_k(top_chunks, rel, k=5)
        mrr = mean_reciprocal_rank(top_chunks, rel)
        results.append({
            "id": item["id"],
            "recall@5": rec,
            "precision@5": prec,
            "mrr": mrr,
            "top_ids": [c["chunk_id"] for c in top_chunks[:5]]
        })
    avg_rec = sum(r["recall@5"] for r in results) / len(results)
    avg_prec = sum(r["precision@5"] for r in results) / len(results)
    avg_mrr = sum(r["mrr"] for r in results) / len(results)
    q003 = next(r for r in results if r["id"] == "Q003")
    print(f"\n--- Strategy: {name} ---")
    print(f"Overall Recall@5:    {avg_rec:.3f}")
    print(f"Overall Precision@5: {avg_prec:.3f}")
    print(f"Overall MRR:         {avg_mrr:.3f}")
    print(f"Q003 Recall@5:       {q003['recall@5']:.3f} | MRR: {q003['mrr']:.3f} | Top: {q003['top_ids']}")
    return avg_rec, avg_prec, avg_mrr, q003

# Strategy 0: Baseline (Current)
def strat_baseline(q):
    cands = hybrid.search(q, limit=10, dense_limit=10, bm25_limit=10)
    return reranker.rerank(q, cands, top_k=5)

# Strategy 1: Pure Hybrid (No CrossEncoder reranking)
def strat_pure_hybrid(q):
    return hybrid.search(q, limit=5, dense_limit=10, bm25_limit=10)

evaluate_strategy("Baseline (Hybrid + CrossEncoder)", strat_baseline)
evaluate_strategy("Pure Hybrid (No CrossEncoder)", strat_pure_hybrid)

vector_store.close()
