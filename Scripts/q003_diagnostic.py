"""
Q003 Diagnostic Script - Investigates the retrieval pipeline for Q003.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import ingest_pdf
from app.embeddings.embedding_model import TextEmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker

QUERY = "Which performance metrics are used to compare the fake news detection models?"
GOLD_CHUNK_IDS = ["Fake news 3 ..pdf_p1_c1", "Fake news 3 ..pdf_p5_c2"]
PDF_PATH = "data/raw/Fake news 3 ..pdf"
COLLECTION_NAME = "research_papers_v2"


def main():
    print("=" * 70)
    print("Q003 DIAGNOSTIC SCRIPT")
    print("=" * 70)
    print(f"\nQuery: {QUERY}")
    print(f"Gold chunks: {GOLD_CHUNK_IDS}")

    # --- Step 1: Ingest and inspect gold chunks ---
    print("\n" + "=" * 70)
    print("STEP 1: CHUNKING - Inspect Gold Standard Chunks")
    print("=" * 70)

    chunks = ingest_pdf(PDF_PATH)
    print(f"Total chunks from PDF: {len(chunks)}")

    all_chunk_ids = [c["chunk_id"] for c in chunks]
    print(f"\nAll chunk IDs:")
    for cid in all_chunk_ids:
        print(f"  {cid}")

    print("\n--- Gold Chunk Content ---")
    found_gold = []
    for chunk in chunks:
        if chunk["chunk_id"] in GOLD_CHUNK_IDS:
            found_gold.append(chunk["chunk_id"])
            print(f"\n>>> GOLD CHUNK: {chunk['chunk_id']}")
            print(f"    Page: {chunk['page_number']}")
            print(f"    Text: {chunk['text'][:600]}")

    missing = set(GOLD_CHUNK_IDS) - set(found_gold)
    if missing:
        print(f"\n!!! GOLD CHUNKS NOT FOUND IN INGESTION: {missing}")
    else:
        print("\n[OK] Both gold chunks found in ingestion.")

    # --- Step 2: Dense retrieval ---
    print("\n" + "=" * 70)
    print("STEP 2: DENSE RETRIEVAL")
    print("=" * 70)

    embedding_model = TextEmbeddingModel()
    vector_store = VectorStore(collection_name=COLLECTION_NAME)

    # Check how many points are in Qdrant
    total_in_qdrant = vector_store.count_chunks()
    print(f"Qdrant collection '{COLLECTION_NAME}' contains {total_in_qdrant} points.")

    # Verify gold chunks exist in Qdrant by chunk_id
    from qdrant_client.models import Filter, FieldCondition, MatchValue

    for gold_id in GOLD_CHUNK_IDS:
        results = vector_store.client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=Filter(
                must=[FieldCondition(key="chunk_id", match=MatchValue(value=gold_id))]
            ),
            limit=1,
            with_payload=True
        )
        points = results[0]
        if points:
            print(f"[IN QDRANT] {gold_id}: YES (page={points[0].payload.get('page_number')})")
        else:
            print(f"[IN QDRANT] {gold_id}: NOT FOUND!")

    # Dense retrieval with large limit
    query_embedding = embedding_model.encode([QUERY])[0]
    dense_results = vector_store.search(query_embedding, limit=15)

    print("\nDense retrieval top-15:")
    dense_gold_found = {}
    for rank, result in enumerate(dense_results, start=1):
        cid = result.payload["chunk_id"]
        is_gold = "*** GOLD ***" if cid in GOLD_CHUNK_IDS else ""
        print(f"  Rank {rank:2d}: {cid:40s} score={result.score:.4f} {is_gold}")
        if cid in GOLD_CHUNK_IDS:
            dense_gold_found[cid] = rank

    print(f"\nDense: Gold chunks found at ranks: {dense_gold_found}")

    # --- Step 3: BM25 retrieval ---
    print("\n" + "=" * 70)
    print("STEP 3: BM25 RETRIEVAL")
    print("=" * 70)

    bm25 = BM25Retriever(chunks)

    # Tokenize query
    query_tokens = bm25._tokenize(QUERY)
    print(f"Query tokens: {query_tokens}")

    # Get scores for all chunks
    import numpy as np
    scores = bm25.bm25.get_scores(query_tokens)
    all_scores = [(chunks[i]["chunk_id"], float(scores[i])) for i in range(len(chunks))]
    all_scores.sort(key=lambda x: x[1], reverse=True)

    print(f"\nBM25 all scores (sorted):")
    for cid, sc in all_scores[:15]:
        is_gold = "*** GOLD ***" if cid in GOLD_CHUNK_IDS else ""
        print(f"  {cid:40s} score={sc:.4f} {is_gold}")

    # BM25 scores for gold chunks
    for gold_id in GOLD_CHUNK_IDS:
        for cid, sc in all_scores:
            if cid == gold_id:
                rank = next(i+1 for i, (c, _) in enumerate(all_scores) if c == gold_id)
                print(f"\nBM25 gold chunk '{gold_id}': score={sc:.4f}, rank={rank}")

    # Show tokens in gold chunks
    print("\n--- BM25 tokenization of gold chunks ---")
    for chunk in chunks:
        if chunk["chunk_id"] in GOLD_CHUNK_IDS:
            tokens = bm25._tokenize(chunk["text"])
            print(f"\nGold chunk {chunk['chunk_id']} tokens (first 40):")
            print(f"  {tokens[:40]}")
            # Check overlap with query
            query_set = set(query_tokens)
            overlap = query_set.intersection(set(tokens))
            print(f"  Query-document token overlap: {overlap}")

    # --- Step 4: Hybrid (RRF) retrieval ---
    print("\n" + "=" * 70)
    print("STEP 4: HYBRID (RRF) RETRIEVAL")
    print("=" * 70)

    hybrid = HybridRetriever(
        embedding_model=embedding_model,
        vector_store=vector_store,
        bm25_retriever=bm25
    )

    hybrid_results = hybrid.search(QUERY, limit=15, dense_limit=15, bm25_limit=15)
    print("\nHybrid top-15:")
    hybrid_gold_found = {}
    for rank, result in enumerate(hybrid_results, start=1):
        cid = result["chunk_id"]
        is_gold = "*** GOLD ***" if cid in GOLD_CHUNK_IDS else ""
        print(f"  Rank {rank:2d}: {cid:40s} rrf={result.get('rrf_score', 0):.5f} "
              f"dense_rank={result.get('dense_rank')} bm25_rank={result.get('bm25_rank')} {is_gold}")
        if cid in GOLD_CHUNK_IDS:
            hybrid_gold_found[cid] = rank

    print(f"\nHybrid: Gold chunks found at ranks: {hybrid_gold_found}")

    # --- Step 5: CrossEncoder reranking ---
    print("\n" + "=" * 70)
    print("STEP 5: CROSSENCODER RERANKING")
    print("=" * 70)

    reranker = CrossEncoderReranker()
    reranked = reranker.rerank(QUERY, hybrid_results, top_k=5)

    print("\nReranked top-5:")
    rerank_gold_found = {}
    for rank, result in enumerate(reranked, start=1):
        cid = result["chunk_id"]
        is_gold = "*** GOLD ***" if cid in GOLD_CHUNK_IDS else ""
        print(f"  Rank {rank}: {cid:40s} rerank_score={result.get('rerank_score', 0):.4f} {is_gold}")
        if cid in GOLD_CHUNK_IDS:
            rerank_gold_found[cid] = rank

    print(f"\nCrossEncoder: Gold chunks found at ranks: {rerank_gold_found}")

    # --- Summary Table ---
    print("\n" + "=" * 70)
    print("DIAGNOSTIC SUMMARY TABLE")
    print("=" * 70)
    print(f"{'Retrieval Stage':<20} {'Relevant chunk found?':<25} {'Rank':<10} Notes")
    print("-" * 70)
    for gold_id in GOLD_CHUNK_IDS:
        short_id = gold_id.split("_p")[1] if "_p" in gold_id else gold_id
        print(f"Dense ({short_id}):".ljust(20),
              "YES" if gold_id in dense_gold_found else "NO",
              str(dense_gold_found.get(gold_id, "-")).ljust(10))
        print(f"BM25 ({short_id}):".ljust(20),
              "YES" if gold_id in {c for c, _ in all_scores[:15]} else "NO", "")
        print(f"Hybrid ({short_id}):".ljust(20),
              "YES" if gold_id in hybrid_gold_found else "NO",
              str(hybrid_gold_found.get(gold_id, "-")).ljust(10))
        print(f"Reranked ({short_id}):".ljust(20),
              "YES" if gold_id in rerank_gold_found else "NO",
              str(rerank_gold_found.get(gold_id, "-")).ljust(10))

    vector_store.close()


if __name__ == "__main__":
    main()
