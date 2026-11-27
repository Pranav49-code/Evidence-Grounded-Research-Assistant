"""
Test fusion of Hybrid Rank and CrossEncoder Rank / Score across all 10 questions.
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

def test_fusion(hybrid_k, ce_weight, k_rrf_hybrid=60, k_rrf_ce=60):
    results = []
    for item in dataset:
        q = item["question"]
        rel = item["relevant_chunk_ids"]
        candidates = hybrid.search(q, limit=hybrid_k, dense_limit=hybrid_k, bm25_limit=hybrid_k)
        
        # CrossEncoder scoring
        pairs = [(q, doc["text"]) for doc in candidates]
        scores = reranker.model.predict(pairs)
        
        # Sort by CE to get CE ranks
        scored_candidates = []
        for doc, sc in zip(candidates, scores):
            doc_copy = doc.copy()
            doc_copy["rerank_score"] = float(sc)
            scored_candidates.append(doc_copy)
            
        scored_candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        
        # Assign CE ranks (1-based)
        for ce_rank, doc in enumerate(scored_candidates, 1):
            doc["ce_rank"] = ce_rank
            
        # Now compute fused score:
        # doc['hybrid_rank'] is original index + 1 in candidates
        for doc in scored_candidates:
            # find original hybrid rank
            h_rank = next(i+1 for i, c in enumerate(candidates) if c["chunk_id"] == doc["chunk_id"])
            doc["hybrid_rank"] = h_rank
            
            # Fused score
            doc["fused_score"] = (1.0 / (k_rrf_hybrid + h_rank)) + ce_weight * (1.0 / (k_rrf_ce + doc["ce_rank"]))
            
        final_top = sorted(scored_candidates, key=lambda x: x["fused_score"], reverse=True)
        
        rec = recall_at_k(final_top, rel, k=5)
        prec = precision_at_k(final_top, rel, k=5)
        mrr = mean_reciprocal_rank(final_top, rel)
        results.append({
            "id": item["id"],
            "recall@5": rec,
            "precision@5": prec,
            "mrr": mrr,
            "top_ids": [c["chunk_id"] for c in final_top[:5]]
        })
        
    avg_rec = sum(r["recall@5"] for r in results) / len(results)
    avg_prec = sum(r["precision@5"] for r in results) / len(results)
    avg_mrr = sum(r["mrr"] for r in results) / len(results)
    q003 = next(r for r in results if r["id"] == "Q003")
    print(f"w={ce_weight:4.1f} | Avg Rec={avg_rec:.3f} | Avg Prec={avg_prec:.3f} | Avg MRR={avg_mrr:.3f} | Q003 Rec={q003['recall@5']:.3f} MRR={q003['mrr']:.3f} Top: {q003['top_ids']}")
    return avg_rec, avg_prec, avg_mrr, q003

print("--- Testing RRF fusion of Hybrid Rank and CrossEncoder Rank ---")
for w in [0.0, 0.2, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 5.0]:
    test_fusion(hybrid_k=10, ce_weight=w)

vector_store.close()
