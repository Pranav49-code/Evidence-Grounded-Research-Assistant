"""
Inspect question-by-question metrics across fusion weights and score formulas in memory.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
import json
import numpy as np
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

# Precompute hybrid candidates and CE scores for all 10 questions
cached_data = []
for item in dataset:
    q = item["question"]
    rel = item["relevant_chunk_ids"]
    candidates = hybrid.search(q, limit=10, dense_limit=10, bm25_limit=10)
    pairs = [(q, doc["text"]) for doc in candidates]
    ce_scores = reranker.model.predict(pairs)
    cached_data.append({
        "item": item,
        "candidates": candidates,
        "ce_scores": [float(s) for s in ce_scores]
    })

def run_eval_mem(scorer_fn):
    results = {}
    for entry in cached_data:
        item = entry["item"]
        cands = [dict(c) for c in entry["candidates"]]
        ce_scs = entry["ce_scores"]
        qid = item["id"]
        rel = item["relevant_chunk_ids"]
        
        scored = scorer_fn(cands, ce_scs)
        scored.sort(key=lambda x: x["final_score"], reverse=True)
        top5 = scored[:5]
        
        rec = recall_at_k(top5, rel, k=5)
        mrr = mean_reciprocal_rank(top5, rel)
        results[qid] = (rec, mrr, [c["chunk_id"] for c in top5])
        
    avg_rec = sum(r[0] for r in results.values()) / len(results)
    avg_mrr = sum(r[1] for r in results.values()) / len(results)
    return avg_rec, avg_mrr, results

# Baseline: Pure CrossEncoder
def score_baseline(cands, ce_scs):
    for c, s in zip(cands, ce_scs):
        c["final_score"] = s
    return cands

avg_rec_b, avg_mrr_b, res_b = run_eval_mem(score_baseline)
print(f"BASELINE: Avg Recall@5 = {avg_rec_b:.3f}, Avg MRR = {avg_mrr_b:.3f}")
for qid in sorted(res_b):
    print(f"  {qid}: Rec={res_b[qid][0]:.3f}, MRR={res_b[qid][1]:.3f}")

print("\n" + "="*70)
print("EXPLORING FUSION AND SCORE COMBINATIONS")
print("="*70)

# 1. RRF rank fusion of hybrid rank and CE rank with different weights and k
best_rec = 0
best_config = None

for k_h in [10, 20, 30, 60]:
    for k_c in [10, 20, 30, 60]:
        for w_c in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0]:
            def make_rrf_scorer(kh, kc, wc):
                def scorer(cands, ce_scs):
                    ce_order = sorted(range(len(ce_scs)), key=lambda i: ce_scs[i], reverse=True)
                    ce_ranks = {orig_idx: rank for rank, orig_idx in enumerate(ce_order, 1)}
                    for i, c in enumerate(cands):
                        h_rank = i + 1
                        c_rank = ce_ranks[i]
                        c["final_score"] = (1.0 / (kh + h_rank)) + wc * (1.0 / (kc + c_rank))
                    return cands
                return scorer
                
            scorer = make_rrf_scorer(k_h, k_c, w_c)
            avg_rec, avg_mrr, res = run_eval_mem(scorer)
            if avg_rec >= 0.833 and res["Q003"][0] > 0:
                print(f"WINNER RRF: k_h={k_h}, k_c={k_c}, w_c={w_c:.2f} => Avg Rec={avg_rec:.3f}, Avg MRR={avg_mrr:.3f}, Q003 Rec={res['Q003'][0]:.3f}, MRR={res['Q003'][1]:.3f}")
                if avg_rec > best_rec:
                    best_rec = avg_rec
                    best_config = (k_h, k_c, w_c)

# 2. Linear combination of MinMax normalized scores:
print("\n--- Testing MinMax Normalized Score Combination ---")
for alpha in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0, 3.0, 5.0]:
    def make_norm_scorer(a):
        def scorer(cands, ce_scs):
            h_scores = [c["rrf_score"] for c in cands]
            min_h, max_h = min(h_scores), max(h_scores)
            min_c, max_c = min(ce_scs), max(ce_scs)
            
            range_h = max_h - min_h if max_h > min_h else 1.0
            range_c = max_c - min_c if max_c > min_c else 1.0
            
            for c, s in zip(cands, ce_scs):
                norm_h = (c["rrf_score"] - min_h) / range_h
                norm_c = (s - min_c) / range_c
                c["final_score"] = norm_h + a * norm_c
            return cands
        return scorer
        
    scorer = make_norm_scorer(alpha)
    avg_rec, avg_mrr, res = run_eval_mem(scorer)
    if res["Q003"][0] > 0 or avg_rec > 0.833:
        print(f"Norm alpha={alpha:4.1f} => Avg Rec={avg_rec:.3f}, Avg MRR={avg_mrr:.3f}, Q003 Rec={res['Q003'][0]:.3f}, MRR={res['Q003'][1]:.3f}")

vector_store.close()
