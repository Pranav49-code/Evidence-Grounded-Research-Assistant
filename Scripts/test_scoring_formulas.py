"""
Find the optimal combination formula that improves Q003 while preserving or improving all other questions.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
import json
import math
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

# Precompute candidates and scores for all 10 questions
eval_data = []
for item in dataset:
    q = item["question"]
    rel = item["relevant_chunk_ids"]
    cands = hybrid.search(q, limit=10, dense_limit=10, bm25_limit=10)
    scores = reranker.model.predict([(q, c["text"]) for c in cands])
    eval_data.append({
        "item": item,
        "candidates": cands,
        "ce_scores": [float(s) for s in scores]
    })

def evaluate_scorer(scorer_fn):
    results = []
    for entry in eval_data:
        item = entry["item"]
        cands = [dict(c) for c in entry["candidates"]]
        ce_scs = entry["ce_scores"]
        
        scored = scorer_fn(cands, ce_scs)
        scored.sort(key=lambda x: x["final_score"], reverse=True)
        top5 = scored[:5]
        
        rel = item["relevant_chunk_ids"]
        rec = recall_at_k(top5, rel, k=5)
        prec = precision_at_k(top5, rel, k=5)
        mrr = mean_reciprocal_rank(top5, rel)
        results.append({
            "id": item["id"],
            "recall": rec,
            "prec": prec,
            "mrr": mrr,
            "top5": [c["chunk_id"].split("_p")[1] for c in top5]
        })
    avg_rec = sum(r["recall"] for r in results) / len(results)
    avg_prec = sum(r["prec"] for r in results) / len(results)
    avg_mrr = sum(r["mrr"] for r in results) / len(results)
    q003 = next(r for r in results if r["id"] == "Q003")
    return avg_rec, avg_prec, avg_mrr, q003, results

# Baseline
def score_baseline(cands, ce_scs):
    for c, s in zip(cands, ce_scs):
        c["final_score"] = s
    return cands

rec_b, prec_b, mrr_b, q003_b, res_b = evaluate_scorer(score_baseline)
print(f"BASELINE: Avg Recall@5 = {rec_b:.3f}, Avg Prec = {prec_b:.3f}, Avg MRR = {mrr_b:.3f}")
print(f"  Q003: Recall={q003_b['recall']:.3f}, MRR={q003_b['mrr']:.3f}, Top5={q003_b['top5']}")

print("\n--- Testing Sigmoid CE + RRF Hybrid Fusion ---")
# Using sigmoid on CE scores so they are in [0, 1] probability space:
# sigmoid(score) + beta * (rrf_score / max_rrf_score)
best_configs = []
for beta in [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]:
    def make_sigmoid_scorer(b):
        def scorer(cands, ce_scs):
            max_rrf = max(c["rrf_score"] for c in cands) if cands else 1.0
            for c, s in zip(cands, ce_scs):
                sig_ce = 1.0 / (1.0 + math.exp(-max(min(s, 20), -20)))
                norm_rrf = c["rrf_score"] / max_rrf
                c["final_score"] = sig_ce + b * norm_rrf
            return cands
        return scorer
        
    avg_rec, avg_prec, avg_mrr, q003, res = evaluate_scorer(make_sigmoid_scorer(beta))
    if q003["recall"] > 0 or avg_rec > rec_b:
        print(f"beta={beta:4.2f} => Avg Rec={avg_rec:.3f}, Avg MRR={avg_mrr:.3f} | Q003 Rec={q003['recall']:.3f}, MRR={q003['mrr']:.3f}, Top5={q003['top5']}")
        if avg_rec >= 0.833 and q003["recall"] > 0:
            best_configs.append((beta, avg_rec, avg_mrr, q003, res))

print("\n--- Testing Softmax CE + Normalized Hybrid Fusion ---")
for beta in [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.8, 1.0, 1.5, 2.0]:
    def make_softmax_scorer(b):
        def scorer(cands, ce_scs):
            max_s = max(ce_scs)
            exp_s = [math.exp(s - max_s) for s in ce_scs]
            sum_exp = sum(exp_s)
            soft_ce = [es / sum_exp for es in exp_s]
            
            sum_rrf = sum(c["rrf_score"] for c in cands)
            norm_rrf = [c["rrf_score"] / sum_rrf for c in cands]
            
            for c, sce, nrrf in zip(cands, soft_ce, norm_rrf):
                c["final_score"] = sce + b * nrrf
            return cands
        return scorer
        
    avg_rec, avg_prec, avg_mrr, q003, res = evaluate_scorer(make_softmax_scorer(beta))
    if q003["recall"] > 0 or avg_rec > rec_b:
        print(f"Softmax beta={beta:4.2f} => Avg Rec={avg_rec:.3f}, Avg MRR={avg_mrr:.3f} | Q003 Rec={q003['recall']:.3f}, MRR={q003['mrr']:.3f}, Top5={q003['top5']}")
        if avg_rec >= 0.833 and q003["recall"] > 0:
            best_configs.append(("softmax", beta, avg_rec, avg_mrr, q003, res))

vector_store.close()
