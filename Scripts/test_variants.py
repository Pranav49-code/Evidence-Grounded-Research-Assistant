"""
Test academic term expansion on all 10 questions.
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

def test_variant(name, expand_fn):
    results = []
    for item in dataset:
        q = item["question"]
        rel = item["relevant_chunk_ids"]
        q_proc = expand_fn(q)
        candidates = hybrid.search(q_proc, limit=12, dense_limit=12, bm25_limit=12)
        top = reranker.rerank(q_proc, candidates, top_k=5)
        rec = recall_at_k(top, rel, k=5)
        prec = precision_at_k(top, rel, k=5)
        mrr = mean_reciprocal_rank(top, rel)
        results.append({
            "id": item["id"],
            "recall": rec,
            "prec": prec,
            "mrr": mrr,
            "top": [c["chunk_id"].split("_p")[1] for c in top]
        })
    avg_rec = sum(r["recall"] for r in results) / len(results)
    avg_prec = sum(r["prec"] for r in results) / len(results)
    avg_mrr = sum(r["mrr"] for r in results) / len(results)
    q003 = next(r for r in results if r["id"] == "Q003")
    print(f"\nVariant: {name}")
    print(f"Average Recall@5:    {avg_rec:.3f}")
    print(f"Average Precision@5: {avg_prec:.3f}")
    print(f"Average MRR:         {avg_mrr:.3f}")
    print(f"Q003: Recall={q003['recall']:.3f}, MRR={q003['mrr']:.3f}, Top={q003['top']}")

# Variant 1: replace 'compare' with 'evaluate'
test_variant("replace compare -> evaluate", 
             lambda q: re.sub(r"\bcompare\b", "evaluate", q, flags=re.IGNORECASE))

# Variant 2: replace 'compare' with 'evaluate or evaluated'
test_variant("replace compare -> evaluate or evaluated", 
             lambda q: re.sub(r"\bcompare\b", "evaluate or evaluated", q, flags=re.IGNORECASE))

# Variant 3: general research synonym expansion
def expand_research(q):
    q = re.sub(r"\bcompare\b", "evaluate or compare", q, flags=re.IGNORECASE)
    q = re.sub(r"\bcomparing\b", "evaluating or comparing", q, flags=re.IGNORECASE)
    q = re.sub(r"\bcomparison\b", "evaluation or comparison", q, flags=re.IGNORECASE)
    return q
test_variant("expand compare -> evaluate or compare", expand_research)

vector_store.close()
