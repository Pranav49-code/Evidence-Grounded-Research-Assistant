"""Explicit, dry-run-first payload migration for a single legacy Qdrant source."""
import argparse
import sys
from pathlib import Path
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.document_registry import (
    LEGACY_PRODUCTION_POINT_COUNT,
    LEGACY_SOURCE,
    PRODUCTION_COLLECTION,
    legacy_document_id,
)


def migrate_document_id(
    client,
    collection,
    source,
    document_id,
    dry_run=True,
    expected_count=LEGACY_PRODUCTION_POINT_COUNT,
):
    if collection != PRODUCTION_COLLECTION:
        raise ValueError(f"Migration is restricted to the production collection {PRODUCTION_COLLECTION!r}.")
    if source != LEGACY_SOURCE:
        raise ValueError(f"Migration is restricted to the validated legacy source {LEGACY_SOURCE!r}.")
    if document_id != legacy_document_id(LEGACY_SOURCE):
        raise ValueError("Document ID does not match the deterministic legacy source mapping.")
    if expected_count != LEGACY_PRODUCTION_POINT_COUNT:
        raise ValueError(f"Migration requires exactly {LEGACY_PRODUCTION_POINT_COUNT} expected points.")

    info = client.get_collection(collection)
    vector_config = info.config.params.vectors
    if getattr(vector_config, "size", None) != 384 or str(getattr(vector_config, "distance", "")).lower() not in {"distance.cosine", "cosine"}:
        raise ValueError("Collection vector configuration does not match 384-dimensional cosine expectations.")
    before = client.count(collection_name=collection, exact=True).count
    if expected_count is not None and before != expected_count:
        raise ValueError(f"Expected {expected_count} points; found {before}.")
    points = []
    offset = None
    while True:
        batch, offset = client.scroll(collection_name=collection, offset=offset,
                                      limit=256, with_payload=True, with_vectors=True)
        points.extend(batch)
        if offset is None:
            break
    sources = {point.payload.get("source") for point in points}
    if sources != {source}:
        raise ValueError(f"Source mapping is ambiguous: found {sorted(str(s) for s in sources)}")
    required = {"chunk_id", "source", "page_number", "chunk_index", "text", "metadata"}
    if len(points) != before or any(not required.issubset(p.payload) for p in points):
        raise ValueError("Point count or payload schema validation failed.")
    if any(getattr(point, "vector", None) is None for point in points):
        raise ValueError("Could not read every vector for preservation verification.")
    conflicts = [p.id for p in points if p.payload.get("document_id") not in (None, document_id)]
    if conflicts:
        raise ValueError("Points already contain conflicting document IDs.")
    pending = [p for p in points if p.payload.get("document_id") is None]
    if not dry_run:
        for point in pending:
            client.set_payload(collection_name=collection, payload={"document_id": document_id},
                               points=[point.id], wait=True)
    after = client.count(collection_name=collection, exact=True).count
    verified = []
    offset = None
    while True:
        batch, offset = client.scroll(collection_name=collection, offset=offset, limit=256,
                                      with_payload=True, with_vectors=True)
        verified.extend(batch)
        if offset is None:
            break
    expected_ids = {p.id for p in points}
    verified_by_id = {point.id: point for point in verified}
    payload_verified = set(verified_by_id) == expected_ids
    vectors_verified = payload_verified
    if payload_verified:
        for original in points:
            actual = verified_by_id[original.id]
            expected_payload = dict(original.payload)
            expected_payload["document_id"] = document_id
            if actual.payload != expected_payload:
                payload_verified = False
            if actual.vector != original.vector:
                vectors_verified = False
    post_migration_verified = after == before and payload_verified and vectors_verified
    if not dry_run and not post_migration_verified:
        raise RuntimeError("Post-migration count, payload, or vector preservation verification failed.")
    return {"collection": collection, "source": source, "document_id": document_id,
            "before_count": before, "after_count": after, "pending_updates": len(pending),
            "dry_run": dry_run, "payload_verified": payload_verified,
            "vectors_verified": vectors_verified,
            "post_migration_verified": post_migration_verified,
            "affected_chunk_ids": [p.payload["chunk_id"] for p in pending],
            "vector_size": info.config.params.vectors.size}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Apply migration; default is dry-run.")
    parser.add_argument("--source", default=LEGACY_SOURCE)
    parser.add_argument("--collection", default=PRODUCTION_COLLECTION)
    parser.add_argument("--expected-count", type=int, default=LEGACY_PRODUCTION_POINT_COUNT)
    args = parser.parse_args()
    doc_id = legacy_document_id(LEGACY_SOURCE)
    client = QdrantClient(path="data/qdrant_storage")
    try:
        print(migrate_document_id(client, args.collection, args.source, doc_id,
                                  dry_run=not args.apply, expected_count=args.expected_count))
    finally:
        client.close()


if __name__ == "__main__":
    main()
