"""
Inspect chunk text for top cross-encoder chunks vs gold chunks.
"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from app.ingestion.pipeline import ingest_pdf

chunks = {c["chunk_id"]: c for c in ingest_pdf("data/raw/Fake news 3 ..pdf")}

target_ids = [
    "Fake news 3 ..pdf_p7_c1",
    "Fake news 3 ..pdf_p7_c0",
    "Fake news 3 ..pdf_p2_c0",
    "Fake news 3 ..pdf_p2_c2",
    "Fake news 3 ..pdf_p1_c1",
    "Fake news 3 ..pdf_p5_c2"
]

for tid in target_ids:
    print(f"==================== {tid} (Page {chunks[tid]['page_number']}) ====================")
    print(chunks[tid]["text"])
    print()
