"""
Test query normalization / expansion across ALL 10 questions.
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

# Let's inspect all 10 questions in dataset:
print("--- ALL 10 QUESTIONS ---")
for it in dataset:
    print(f"{it['id']}: {it['question']}")

# Let's test a general research query preprocessor:
# In academic/scientific literature, model "comparison" is framed as model "evaluation" / "evaluate".
# When a query contains "compare" or "comparing" in the context of models/systems/algorithms,
# normalizing or expanding to "evaluate" bridges the vocabulary mismatch between benchmark questions and research papers.

def preprocess_query(query: str) -> str:
    # General linguistic normalization for research paper QA:
    # "compare ... models" -> "evaluate ... models"
    # Replace "compare" with "evaluate" when discussing models/algorithms/performance
    processed = re.sub(r"\bcompare\b", "evaluate", query, flags=re.IGNORECASE)
    processed = re.sub(r"\bcomparing\b", "evaluating", processed, flags=re.IGNORECASE)
    processed = re.sub(r"\bcomparison\b", "evaluation", processed, flags=re.IGNORECASE)
    return processed

print("\n--- Testing Preprocessed Query on ALL 10 questions ---")
results = []
for item in dataset:
    q = item["question"]
    rel = item["relevant_chunk_ids"]
    
    # Process query
    clean_q = preprocess_query(q)
    
    # Hybrid retrieval
    candidates = hybrid.search(
        query=clean_q,
        limit=10,
        dense_limit=10,
        bm25_limit=10
    )
    
    # Reranking
    retrieved = reranker.rerank(
        query=clean_q,
        documents=candidates,
        top_k=5
    )
    
    rec = recall_at_k(retrieved, rel, k=5)
    prec = precision_at_k(retrieved, rel, k=5)
    mrr = mean_reciprocal_rank(retrieved, rel)
    
    results.append({
        "id": item["id"],
        "recall@5": rec,
        "precision@5": prec,
        "mrr": mrr,
        "top": [c["chunk_id"].split("_p")[1] for c in retrieved]
    })
    print(f"{item['id']}: Rec={rec:.3f}, Prec={prec:.3f}, MRR={mrr:.3f} | Top: {results[-1]['top']}")

avg_rec = sum(r["recall@5"] for r in results) / len(results)
avg_prec = sum(r["precision@5"] for r in results) / len(results)
avg_mrr = sum(r["mrr"] for r in results) / len(results)

print("\n================== SUMMARY ==================")
print(f"Average Recall@5:    {avg_rec:.3f}")
print(f"Average Precision@5: {avg_prec:.3f}")
print(f"Average MRR:         {avg_mrr:.3f}")

vector_store.close()
