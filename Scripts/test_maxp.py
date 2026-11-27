"""
Test MaxP (Max-sentence/passage scoring) with CrossEncoder.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import ingest_pdf
from app.ingestion.chunker import split_sentences
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker

QUERY = "Which performance metrics are used to compare the fake news detection models?"
chunks = ingest_pdf("data/raw/Fake news 3 ..pdf")
reranker = CrossEncoderReranker()

# Test the individual sentences of 5_c2 and 1_c1
target_chunks = ["Fake news 3 ..pdf_p5_c2", "Fake news 3 ..pdf_p1_c1"]
chunk_map = {c["chunk_id"]: c for c in chunks}

for cid in target_chunks:
    c = chunk_map[cid]
    sents = split_sentences(c["text"])
    print(f"\n=== SENTENCES OF {cid} ===")
    pairs = [(QUERY, s) for s in sents]
    scores = reranker.model.predict(pairs)
    for s, sc in sorted(zip(sents, scores), key=lambda x: x[1], reverse=True):
        print(f"  Score: {sc:.4f} | Text: {s[:120]}...")

