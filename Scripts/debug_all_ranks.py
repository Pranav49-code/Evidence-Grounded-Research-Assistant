"""
Print ranks of relevant chunks for all questions in Hybrid vs CrossEncoder.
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

print(f"{'QID':<6} {'Gold Chunks':<45} {'Hybrid Ranks':<25} {'CE Ranks':<20}")
print("-" * 100)

for item in dataset:
    q = item["question"]
    rel = item["relevant_chunk_ids"]
    candidates = hybrid.search(q, limit=15, dense_limit=15, bm25_limit=15)
    
    # get hybrid rank of each gold chunk
    cand_ids = [c["chunk_id"] for c in candidates]
    h_ranks = []
    for g in rel:
        if g in cand_ids:
            h_ranks.append(f"{g.split('_p')[1]}:#{cand_ids.index(g)+1}")
        else:
            h_ranks.append(f"{g.split('_p')[1]}:NOT_IN_15")
            
    # get CE rank among all 15 candidates
    pairs = [(q, c["text"]) for c in candidates]
    scores = reranker.model.predict(pairs)
    ce_sorted = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    ce_ranks = []
    for g in rel:
        if g in cand_ids:
            orig_idx = cand_ids.index(g)
            ce_rank = ce_sorted.index(orig_idx) + 1
            ce_ranks.append(f"{g.split('_p')[1]}:#{ce_rank}")
            
    print(f"{item['id']:<6} {str([g.split('_p')[1] for g in rel]):<45} {', '.join(h_ranks):<25} {', '.join(ce_ranks):<20}")

vector_store.close()
