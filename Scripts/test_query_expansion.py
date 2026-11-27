"""
Test Query Expansion / Terminology Mapping across all 10 questions.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
import json
import re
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

# Let's test standard query expansion for research retrieval:
# In academic research RAG, questions asking for "metrics" or "compare" often correspond to "evaluation", "evaluated", "measures"
RESEARCH_SYNONYMS = {
    "metrics": "metrics evaluation evaluate evaluated",
    "compare": "compare comparison evaluate evaluated evaluation",
}

def expand_query(q: str) -> str:
    words = q.split()
    expanded = []
    for w in words:
        clean_w = re.sub(r"[^\w]", "", w.lower())
        if clean_w in RESEARCH_SYNONYMS:
            expanded.append(f"{w} {RESEARCH_SYNONYMS[clean_w]}")
        else:
            expanded.append(w)
    return " ".join(expanded)

print("Original Q003:", dataset[2]["question"])
print("Expanded Q003:", expand_query(dataset[2]["question"]))

# Let's test:
# 1. Expand query for BM25 and/or Dense and/or Reranker
for mode in ["bm25_only", "dense_and_bm25", "all"]:
    results = []
    for item in dataset:
        q = item["question"]
        rel = item["relevant_chunk_ids"]
        exp_q = expand_query(q)
        
        q_dense = exp_q if mode in ["dense_and_bm25", "all"] else q
        q_bm25 = exp_q if mode in ["bm25_only", "dense_and_bm25", "all"] else q
        q_ce = exp_q if mode == "all" else q
        
        # Dense
        q_emb = embedding_model.encode([q_dense])[0]
        dense_results = vector_store.search(q_emb, limit=10)
        
        # BM25
        bm25_results = bm25.search(q_bm25, limit=10)
        
        # Fuse with RRF
        fused = {}
        for rank, res in enumerate(dense_results, 1):
            cid = res.payload["chunk_id"]
            if cid not in fused:
                fused[cid] = {**res.payload, "rrf": 0.0}
            fused[cid]["rrf"] += 1.0 / (60 + rank)
            
        for rank, res in enumerate(bm25_results, 1):
            cid = res["chunk_id"]
            if cid not in fused:
                fused[cid] = {key: val for key, val in res.items() if key != "score"}
                fused[cid]["rrf"] = 0.0
            fused[cid]["rrf"] += 1.0 / (60 + rank)
            
        candidates = sorted(fused.values(), key=lambda x: x["rrf"], reverse=True)[:10]
        
        # Rerank with CrossEncoder
        reranked = reranker.rerank(q_ce, candidates, top_k=5)
        
        rec = recall_at_k(reranked, rel, k=5)
        prec = precision_at_k(reranked, rel, k=5)
        mrr = mean_reciprocal_rank(reranked, rel)
        results.append({
            "id": item["id"],
            "recall@5": rec,
            "precision@5": prec,
            "mrr": mrr,
            "top_ids": [c["chunk_id"] for c in reranked[:5]]
        })
        
    avg_rec = sum(r["recall@5"] for r in results) / len(results)
    avg_prec = sum(r["precision@5"] for r in results) / len(results)
    avg_mrr = sum(r["mrr"] for r in results) / len(results)
    q003 = next(r for r in results if r["id"] == "Q003")
    print(f"\nMode: {mode}")
    print(f"Overall Recall@5:    {avg_rec:.3f}")
    print(f"Overall Precision@5: {avg_prec:.3f}")
    print(f"Overall MRR:         {avg_mrr:.3f}")
    print(f"Q003 Recall@5:       {q003['recall@5']:.3f} | MRR: {q003['mrr']:.3f} | Top: {q003['top_ids']}")

vector_store.close()
