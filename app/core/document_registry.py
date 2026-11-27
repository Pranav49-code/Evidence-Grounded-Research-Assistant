"""Document registry helpers and the explicit legacy-source identity mapping."""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LEGACY_ID_NAMESPACE = uuid.UUID("4d8b4cde-9e8c-4ac1-b342-01cc20e26f33")
LEGACY_SOURCE = "Fake news 3 ..pdf"
LEGACY_PRODUCTION_POINT_COUNT = 38
PRODUCTION_COLLECTION = "research_papers"
REGISTRY_PATH = Path("data/documents/registry.json")


def legacy_document_id(source: str = LEGACY_SOURCE) -> str:
    """Stable v5 identity for the explicitly mapped pre-registry source."""
    return str(uuid.uuid5(LEGACY_ID_NAMESPACE, f"legacy-production-source:{source}"))


def read_registry(path: Path = REGISTRY_PATH) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Document registry cannot be read safely.") from error
    if not isinstance(value, dict) or any(not isinstance(v, dict) for v in value.values()):
        raise ValueError("Document registry has an invalid structure.")
    return value


def write_registry(path: Path, records: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    try:
        with temp.open("w", encoding="utf-8") as stream:
            json.dump(records, stream, indent=2)
            stream.flush()
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def ensure_legacy_record(path: Path, source: str, point_count: int) -> dict[str, dict[str, Any]]:
    """Create only the named legacy mapping; refuse count or record conflicts."""
    if source != LEGACY_SOURCE or point_count != LEGACY_PRODUCTION_POINT_COUNT:
        raise ValueError("Legacy mapping requires the configured source and 38 validated production points.")
    records = read_registry(path)
    doc_id = legacy_document_id(source)
    existing = records.get(doc_id)
    if existing:
        if existing.get("original_filename", existing.get("filename")) != source:
            raise ValueError("Legacy document registry mapping conflicts with the configured source.")
        if existing.get("status") != "ready":
            raise ValueError("Legacy document registry entry is not ready.")
        return records
    now = datetime.now(timezone.utc).isoformat()
    records[doc_id] = {
        "document_id": doc_id,
        "original_filename": source,
        "stored_filename": source,
        "file_size": 0,
        "status": "ready",
        "created_at": now,
        "updated_at": now,
        "chunk_count": point_count,
        "metadata": {"identity_origin": "explicit legacy production mapping"},
        "filename": source,
        "size_bytes": 0,
    }
    write_registry(path, records)
    return records
