import os, sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
from app.retrieval.vector_store import VectorStore
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.bm25 import BM25Retriever
from app.ingestion.pipeline import ingest_pdf

chunks = ingest_pdf('data/raw/Fake news 3 ..pdf')
vs = VectorStore(collection_name='research_papers_v2')
emb = TextEmbeddingModel()
bm = BM25Retriever(chunks)

q = 'Which feature engineering and text preprocessing techniques are used to generate feature vectors?'
d_res = vs.search(emb.encode([q])[0], limit=15)
b_res = bm.search(q, limit=15)

print('Q002 Dense rankings:')
for r, hit in enumerate(d_res, 1):
    cid = hit.payload['chunk_id']
    is_gold = ' <-- GOLD' if cid == 'Fake news 3 ..pdf_p1_c0' else ''
    print(f' {r:2d}. {cid:30s} score={hit.score:.4f}{is_gold}')

print('\nQ002 BM25 rankings:')
for r, hit in enumerate(b_res, 1):
    cid = hit['chunk_id']
    is_gold = ' <-- GOLD' if cid == 'Fake news 3 ..pdf_p1_c0' else ''
    print(f' {r:2d}. {cid:30s} score={hit["score"]:.4f}{is_gold}')

vs.close()
