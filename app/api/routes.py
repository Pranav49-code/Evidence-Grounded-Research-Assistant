import json
import logging
import traceback
import uuid
from functools import lru_cache
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.schemas import (
    AskRequest,
    AskResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    ConversationUpdateRequest,
    DashboardStatsResponse,
    DocumentResponse,
)
from app.auth.dependencies import get_current_user
from app.db.database import get_db
from app.db.models import Conversation, ConversationMessage, User
from app.core.document_registry import (
    LEGACY_PRODUCTION_POINT_COUNT,
    LEGACY_SOURCE,
    PRODUCTION_COLLECTION,
    ensure_legacy_record,
    legacy_document_id,
)
from app.ingestion.pipeline import ingest_pdf
from app.core.safe_logging import sanitize_log_text

router = APIRouter()
logger = logging.getLogger(__name__)
DATA_ROOT = Path("data/documents")
UPLOAD_DIR = DATA_ROOT / "uploads"
REGISTRY_PATH = DATA_ROOT / "registry.json"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
RAG_COLLECTION = PRODUCTION_COLLECTION


@lru_cache(maxsize=1)
def _embedding_model():
    from app.embeddings.embedding_model import TextEmbeddingModel
    return TextEmbeddingModel()


def _persist_document_chunks(chunks: list[dict], document_id: str) -> None:
    from app.retrieval.vector_store import VectorStore
    if any(chunk.get("document_id") != document_id for chunk in chunks):
        raise ValueError("Ingestion returned chunks without the expected document ID.")
    if not chunks:
        raise ValueError("The PDF produced no searchable chunks.")
    store = VectorStore(collection_name=RAG_COLLECTION)
    try:
        embeddings = _embedding_model().encode([chunk["text"] for chunk in chunks])
        store.add_chunks(chunks, embeddings)
    except Exception as error:
        try:
            store.delete_document_points(document_id)
        except Exception as cleanup_error:
            raise RuntimeError("Document persistence failed and Qdrant rollback failed.") from cleanup_error
        raise error
    finally:
        store.close()


def _rollback_document(document_id: str) -> None:
    from app.retrieval.vector_store import VectorStore
    store = VectorStore(collection_name=RAG_COLLECTION)
    try:
        store.delete_document_points(document_id)
    finally:
        store.close()


def _read_registry() -> dict[str, dict[str, Any]]:
    if not REGISTRY_PATH.exists():
        return {}
    try:
        value = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or any(not isinstance(record, dict) for record in value.values()):
            raise HTTPException(status_code=500, detail="Document registry is unavailable.")
        return value
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Document registry is unavailable.")


def _write_registry(registry: dict[str, dict[str, Any]]) -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    temporary = DATA_ROOT / f".{REGISTRY_PATH.name}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(registry, stream, indent=2)
            stream.flush()
        temporary.replace(REGISTRY_PATH)
    finally:
        temporary.unlink(missing_ok=True)


def _legacy_document_filter_ready() -> bool:
    """Check the complete legacy identity mapping without loading retrieval models."""
    from qdrant_client import QdrantClient
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    client = QdrantClient(path="data/qdrant_storage")
    try:
        if not client.collection_exists(PRODUCTION_COLLECTION):
            return False
        result = client.count(
            collection_name=PRODUCTION_COLLECTION,
            count_filter=Filter(must=[
                FieldCondition(key="document_id", match=MatchValue(value=legacy_document_id())),
                FieldCondition(key="source", match=MatchValue(value=LEGACY_SOURCE)),
            ]),
            exact=True,
        )
        return result.count == LEGACY_PRODUCTION_POINT_COUNT
    finally:
        client.close()


def _is_owned_ready_record(record: dict[str, Any] | None, document_id: str, owner_id: str) -> bool:
    if record is None or record.get("owner_id") != owner_id:
        return False
    if record.get("status") != "ready":
        return False
    chunk_count = record.get("chunk_count")
    return (
        record.get("document_id") == document_id
        and isinstance(chunk_count, int)
        and not isinstance(chunk_count, bool)
        and chunk_count > 0
    )


def _validate_selected_documents(document_ids: list[str] | None, owner_id: str) -> list[str]:
    registry = _read_registry()
    if document_ids is None:
        return [
            doc_id
            for doc_id, record in registry.items()
            if _is_owned_ready_record(record, doc_id, owner_id)
        ]
    if not document_ids:
        raise HTTPException(
            status_code=422,
            detail="document_ids must not be empty; omit the field to search all documents.",
        )
    if any(not isinstance(value, str) or not value.strip() for value in document_ids):
        raise HTTPException(status_code=422, detail="document_ids must contain non-empty strings.")

    selected = list(dict.fromkeys(document_ids))
    for document_id in selected:
        record = registry.get(document_id)
        if record is None or record.get("owner_id") != owner_id:
            raise HTTPException(status_code=422, detail=f"Unknown document_id: {document_id}.")
        if record.get("status") != "ready":
            raise HTTPException(
                status_code=422,
                detail=f"Document {document_id} is not ready for retrieval.",
            )
        chunk_count = record.get("chunk_count")
        if (
            record.get("document_id") != document_id
            or not isinstance(chunk_count, int)
            or isinstance(chunk_count, bool)
            or chunk_count <= 0
        ):
            raise HTTPException(
                status_code=422,
                detail=f"Document {document_id} has incomplete registry metadata.",
            )
    return selected


@router.get("/health")
def health():
    from app.db.database import database_available

    if not database_available:
        return {"status": "degraded", "message": "Database is unavailable."}
    return {"status": "healthy", "message": "API and database are ready."}


@router.post("/api/documents/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".pdf") or file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Upload must be a PDF file.")
    document_id = str(uuid.uuid4())
    stored_filename = f"{document_id}.pdf"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / stored_filename
    size = 0
    created = datetime.now(timezone.utc).isoformat()
    registry = _read_registry()
    record = {
        "document_id": document_id,
        "owner_id": current_user.id,
        "original_filename": filename,
        "stored_filename": stored_filename,
        "file_size": 0,
        "status": "ingesting",
        "created_at": created,
        "updated_at": created,
        "chunk_count": 0,
        "metadata": {},
        # Compatibility aliases retained for existing API clients.
        "filename": filename,
        "size_bytes": 0,
    }
    try:
        with path.open("wb") as target:
            while block := await file.read(1024 * 1024):
                size += len(block)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="PDF exceeds the 20 MiB upload limit.")
                target.write(block)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")
        record["file_size"] = record["size_bytes"] = size
        registry[document_id] = record
        _write_registry(registry)
        chunks = ingest_pdf(path, document_id=document_id, original_filename=filename)
        _persist_document_chunks(chunks, document_id)
        record["chunk_count"] = len(chunks)
        record["metadata"] = dict(chunks[0].get("metadata") or {}) if chunks else {}
        record["metadata"]["content_type"] = file.content_type
        record["status"] = "ready"
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        registry[document_id] = record
        _write_registry(registry)
        return record
    except HTTPException:
        path.unlink(missing_ok=True)
        registry.pop(document_id, None)
        try:
            _write_registry(registry)
        except Exception:
            pass
        raise
    except Exception:
        cleanup_error = None
        try:
            _rollback_document(document_id)
        except Exception as error:
            cleanup_error = error
        if cleanup_error is None:
            path.unlink(missing_ok=True)
            registry.pop(document_id, None)
        else:
            record["status"] = "failed_cleanup_required"
            record["updated_at"] = datetime.now(timezone.utc).isoformat()
            record["cleanup_error"] = "Qdrant cleanup failed; manual recovery is required."
            registry[document_id] = record
        try:
            _write_registry(registry)
        except Exception:
            pass
        if cleanup_error:
            raise HTTPException(status_code=500, detail="Document failed and cleanup needs operator attention.")
        raise HTTPException(status_code=422, detail="PDF ingestion or persistence failed.")
    finally:
        await file.close()


@router.get("/api/documents", response_model=list[DocumentResponse])
def list_documents(current_user: User = Depends(get_current_user)):
    return [
        record
        for record in _read_registry().values()
        if record.get("owner_id") == current_user.id
    ]


@router.get("/api/documents/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str, current_user: User = Depends(get_current_user)):
    record = _read_registry().get(document_id)
    if record is None or record.get("owner_id") != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")
    return record


@router.delete("/api/documents/{document_id}")
def delete_document(document_id: str, current_user: User = Depends(get_current_user)):
    registry = _read_registry()
    record = registry.get(document_id)
    if record is None or record.get("owner_id") != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")

    # 1. Remove Qdrant vectors for this exact document_id
    try:
        _rollback_document(document_id)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to delete document vectors.",
        ) from exc

    # 2. Remove stored PDF file safely (prevent path traversal)
    stored_filename = record.get("stored_filename")
    if isinstance(stored_filename, str) and stored_filename.strip():
        data_root_resolved = DATA_ROOT.resolve()
        candidate = (DATA_ROOT / stored_filename).resolve()
        if candidate.parent == data_root_resolved and candidate.name == stored_filename:
            candidate.unlink(missing_ok=True)

    # 3. Remove registry entry
    del registry[document_id]
    _write_registry(registry)

    return {"message": "Document deleted successfully.", "document_id": document_id}


@router.post("/api/ask", response_model=AskResponse)
def ask(
    request: AskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    request_id = str(uuid.uuid4())
    if not request.question.strip():
        raise HTTPException(status_code=422, detail="Question must not be empty.")

    conversation: Conversation | None = None
    if request.conversation_id is not None:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == request.conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

    selected_document_ids = _validate_selected_documents(
        request.document_ids, owner_id=current_user.id
    )
    if not selected_document_ids:
        response = {
            "question": request.question,
            "answer": "No owned documents are available to answer this question.",
            "generated_answer": "",
            "status": "INSUFFICIENT_EVIDENCE",
            "retrieved_evidence": [],
            "citations": [],
            "claims": [],
            "verification_results": [],
            "abstention": {
                "abstained": True,
                "reason": "No owned documents are available.",
            },
            "conversation_id": request.conversation_id,
        }
        if conversation is not None:
            _persist_ask_exchange(db, conversation, current_user.id, request.question, response)
        return response
    from app.generation.rag_pipeline import RAGPipeline
    pipeline = None
    try:
        pipeline = RAGPipeline()
        result = pipeline.ask(request.question, document_ids=selected_document_ids)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        logger.error("/api/ask failed request_id=%s stage=rag_pipeline\n%s", request_id, sanitize_log_text(traceback.format_exc()))
        raise HTTPException(status_code=502, detail="Question answering failed.")
    finally:
        if pipeline is not None:
            pipeline.close()
    evidence = result.get("retrieved_chunks", [])
    citations = [entry for item in result.get("verification_results", []) for entry in item.get("evidence", [])]
    response = {"question": result.get("question", request.question), "answer": result.get("answer", ""),
            "generated_answer": result.get("generated_answer", ""), "status": result.get("status", "UNKNOWN"),
            "retrieved_evidence": evidence, "citations": citations, "claims": result.get("claims", []),
            "verification_results": result.get("verification_results", []), "abstention": result.get("abstention", {}),
            "conversation_id": request.conversation_id}
    if conversation is not None:
        _persist_ask_exchange(db, conversation, current_user.id, request.question, response)
    logger.info("/api/ask completed request_id=%s stage=response_serialization status=%s evidence_count=%d citation_count=%d", request_id, response["status"], len(evidence), len(citations))
    return response


def _derive_conversation_title(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    if len(cleaned) <= 60:
        return cleaned
    return f"{cleaned[:57]}..."


def _persist_ask_exchange(
    db: Session,
    conversation: Conversation,
    user_id: str,
    question: str,
    response: dict[str, Any],
) -> None:
    now = datetime.now(timezone.utc)
    user_msg = ConversationMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="user",
        content=question.strip(),
        created_at=now,
    )
    metadata = {
        "generated_answer": response.get("generated_answer", ""),
        "retrieved_evidence": response.get("retrieved_evidence", []),
        "citations": response.get("citations", []),
        "claims": response.get("claims", []),
        "verification_results": response.get("verification_results", []),
        "abstention": response.get("abstention", {}),
    }
    abstention = response.get("abstention") or {}
    assistant_msg = ConversationMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="assistant",
        content=response.get("answer", ""),
        answer_status=response.get("status"),
        abstained=bool(abstention.get("abstained")) or response.get("status") == "INSUFFICIENT_EVIDENCE",
        metadata_json=json.dumps(metadata),
        created_at=now,
    )
    if not conversation.title or conversation.title == "New Research":
        conversation.title = _derive_conversation_title(question)
    conversation.updated_at = now
    db.add(user_msg)
    db.add(assistant_msg)
    db.add(conversation)
    db.commit()


def _to_message_response(msg: ConversationMessage) -> ConversationMessageResponse:
    metadata: dict[str, Any] = {}
    if msg.metadata_json:
        try:
            parsed = json.loads(msg.metadata_json)
            if isinstance(parsed, dict):
                metadata = parsed
        except json.JSONDecodeError:
            metadata = {}
    return ConversationMessageResponse(
        id=msg.id,
        role=msg.role,
        content=msg.content,
        answer_status=msg.answer_status,
        abstained=bool(msg.abstained),
        metadata=metadata,
        created_at=msg.created_at,
    )


@router.get("/api/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    registry = _read_registry()
    total_documents = sum(
        1
        for record in registry.values()
        if record.get("owner_id") == current_user.id and record.get("status") == "ready"
    )
    research_queries = (
        db.query(func.count(ConversationMessage.id))
        .filter(
            ConversationMessage.user_id == current_user.id,
            ConversationMessage.role == "user",
        )
        .scalar()
        or 0
    )
    verified_answers = (
        db.query(func.count(ConversationMessage.id))
        .filter(
            ConversationMessage.user_id == current_user.id,
            ConversationMessage.role == "assistant",
            ConversationMessage.answer_status == "VERIFIED",
            ConversationMessage.abstained.is_(False),
        )
        .scalar()
        or 0
    )
    abstained_answers = (
        db.query(func.count(ConversationMessage.id))
        .filter(
            ConversationMessage.user_id == current_user.id,
            ConversationMessage.role == "assistant",
            (ConversationMessage.abstained.is_(True))
            | (ConversationMessage.answer_status == "INSUFFICIENT_EVIDENCE"),
        )
        .scalar()
        or 0
    )
    return DashboardStatsResponse(
        total_documents=total_documents,
        research_queries=research_queries,
        verified_answers=verified_answers,
        abstained_answers=abstained_answers,
    )


@router.get("/api/conversations", response_model=list[ConversationSummaryResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.is_pinned.desc(), Conversation.updated_at.desc())
        .all()
    )
    if not conversations:
        return []
    counts = dict(
        db.query(
            ConversationMessage.conversation_id,
            func.count(ConversationMessage.id),
        )
        .filter(ConversationMessage.user_id == current_user.id)
        .group_by(ConversationMessage.conversation_id)
        .all()
    )
    return [
        ConversationSummaryResponse(
            id=c.id,
            title=c.title,
            is_pinned=bool(c.is_pinned),
            message_count=counts.get(c.id, 0),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in conversations
    ]


@router.post("/api/conversations", response_model=ConversationDetailResponse, status_code=201)
def create_conversation(
    payload: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    conv = Conversation(
        user_id=current_user.id,
        title=payload.title,
        is_pinned=False,
        created_at=now,
        updated_at=now,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        is_pinned=bool(conv.is_pinned),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[],
    )


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = (
        db.query(ConversationMessage)
        .filter(
            ConversationMessage.conversation_id == conv.id,
            ConversationMessage.user_id == current_user.id,
        )
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        is_pinned=bool(conv.is_pinned),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[_to_message_response(m) for m in messages],
    )


@router.patch("/api/conversations/{conversation_id}", response_model=ConversationSummaryResponse)
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if payload.title is not None:
        conv.title = payload.title
    if payload.is_pinned is not None:
        conv.is_pinned = payload.is_pinned
    conv.updated_at = datetime.now(timezone.utc)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    message_count = (
        db.query(func.count(ConversationMessage.id))
        .filter(ConversationMessage.conversation_id == conv.id)
        .scalar()
        or 0
    )
    return ConversationSummaryResponse(
        id=conv.id,
        title=conv.title,
        is_pinned=bool(conv.is_pinned),
        message_count=message_count,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete("/api/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.query(ConversationMessage).filter(
        ConversationMessage.conversation_id == conv.id,
        ConversationMessage.user_id == current_user.id,
    ).delete(synchronize_session=False)
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted successfully.", "conversation_id": conversation_id}
