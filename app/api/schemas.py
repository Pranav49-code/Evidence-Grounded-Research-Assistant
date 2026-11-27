from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class DocumentResponse(BaseModel):
    document_id: str
    original_filename: str
    stored_filename: str
    file_size: int
    status: str
    created_at: str
    updated_at: str
    chunk_count: int
    # Legacy response aliases retained for existing clients.
    filename: str
    size_bytes: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    document_ids: list[str] | None = None
    conversation_id: str | None = None


class EvidenceResponse(BaseModel):
    chunk_id: str
    document_id: str | None = None
    source: str | None = None
    page_number: int | None = None
    text: str
    rerank_score: float | None = None


class AskResponse(BaseModel):
    question: str
    answer: str
    generated_answer: str
    status: str
    retrieved_evidence: list[EvidenceResponse]
    citations: list[dict[str, Any]]
    claims: list[str]
    verification_results: list[dict[str, Any]]
    abstention: dict[str, Any]
    conversation_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    message: str


class DashboardStatsResponse(BaseModel):
    total_documents: int
    research_queries: int
    verified_answers: int
    abstained_answers: int


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Research", min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be empty.")
        return cleaned[:120]


class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    is_pinned: bool | None = None

    @field_validator("title")
    @classmethod
    def validate_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be empty.")
        return cleaned[:120]


class ConversationMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    answer_status: str | None = None
    abstained: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    id: str
    title: str
    is_pinned: bool
    message_count: int
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    id: str
    title: str
    is_pinned: bool
    created_at: datetime
    updated_at: datetime
    messages: list[ConversationMessageResponse]
