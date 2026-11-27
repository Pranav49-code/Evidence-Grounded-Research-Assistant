// ─── Document types ───────────────────────────────────────────────────────────

export type DocumentProcessingStatus = "ready" | "ingesting" | "failed_cleanup_required" | string;

export type DocumentUploadPhase =
  | "idle"
  | "selected"
  | "uploading"
  | "uploaded"
  | "processing"
  | "ready"
  | "failed";

/**
 * Matches the FastAPI backend document response contract:
 * GET /api/documents, GET /api/documents/{document_id}, POST /api/documents/upload
 */
export interface ApiDocument {
  document_id: string;
  original_filename: string;
  stored_filename: string;
  file_size: number;
  status: string;
  created_at: string;
  updated_at: string;
  chunk_count: number;
  filename: string;
  size_bytes: number;
  metadata: Record<string, unknown>;
}

export type DocumentUploadResponse = ApiDocument;

/**
 * UI representation for items in the Document Library.
 * Fields are optional where sample/placeholder records do not have live backend values.
 */
export interface DocumentLibraryItem {
  key: string;
  documentId?: string;
  originalFilename: string;
  storedFilename?: string;
  title?: string;
  documentType: "PDF";
  fileSize?: number;
  uploadedAt?: string;
  updatedAt?: string;
  status: DocumentProcessingStatus;
  chunkCount?: number | null;
  isSample?: boolean;
}

export interface Document {
  id: string;
  title: string;
  filename: string;
  fileSize: number;
  mimeType: string;
  uploadedAt: string;
  status: "processing" | "ready" | "error";
  chunkCount?: number;
  pageCount?: number;
}

// ─── Research / Query types ───────────────────────────────────────────────────

export type ResearchAnswerStatus = "VERIFIED" | "ABSTAINED";

export type ClaimVerdict =
  | "SUPPORTED"
  | "CONTRADICTED"
  | "NOT_ENOUGH_EVIDENCE";

/**
 * Matches app/api/schemas.py -> EvidenceResponse
 */
export interface EvidenceResponse {
  chunk_id: string;
  document_id?: string | null;
  source?: string | null;
  page_number?: number | null;
  text: string;
  rerank_score?: number | null;
}

/**
 * Matches citation entries serialized from verification_results[].evidence in app/api/routes.py
 */
export interface ApiCitation {
  chunk_id: string;
  source?: string | null;
  page_number?: number | null;
  page?: number | null;
  document_id?: string | null;
}

/**
 * Matches verification_results[] produced by app/verification/claim_verifier.py
 */
export interface ApiVerificationResult {
  claim: string;
  verdict: ClaimVerdict | string;
  explanation?: string | null;
  evidence?: ApiCitation[];
  evidence_refs?: Array<string | ApiCitation>;
}

/**
 * Matches app/verification/abstention.py -> AbstentionController.should_abstain
 */
export interface AbstentionInfo {
  abstain?: boolean;
  abstained?: boolean;
  reason?: string | null;
}

/**
 * Matches app/api/schemas.py -> AskResponse
 */
export interface AskResponse {
  question: string;
  answer: string;
  generated_answer: string;
  status: ResearchAnswerStatus | string;
  retrieved_evidence: EvidenceResponse[];
  citations: ApiCitation[];
  claims: string[];
  verification_results: ApiVerificationResult[];
  abstention: AbstentionInfo;
}

export interface AskRequest {
  question: string;
  document_ids?: string[] | null;
}

export type ChatMessageRole = "user" | "assistant";
export type ChatMessageState = "sending" | "complete" | "demo" | "error";

export interface ChatMessage {
  id: string;
  role: ChatMessageRole;
  content: string;
  generatedAnswer?: string;
  timestamp?: string;
  messageStatus?: ChatMessageState;
  answerStatus?: ResearchAnswerStatus;
  abstention?: AbstentionInfo;
  retrievedEvidence?: EvidenceResponse[];
  citations?: ApiCitation[];
  claims?: string[];
  verificationResults?: ApiVerificationResult[];
  isDemo?: boolean;
}

export interface ResearchConversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  isDemo?: boolean;
}

export interface Citation {
  documentId: string;
  documentTitle: string;
  chunkId: string;
  excerpt: string;
  page?: number;
  score: number;
}

export interface ResearchQuery {
  id: string;
  question: string;
  answer: string;
  citations: Citation[];
  confidence: "high" | "medium" | "low" | "insufficient";
  createdAt: string;
  documentsUsed: number;
}

// ─── Dashboard / Stats types ──────────────────────────────────────────────────

export interface DashboardStats {
  totalDocuments: number;
  totalQueries: number;
  avgCitationsPerQuery: number;
  documentsThisWeek: number;
}

export interface ActivityItem {
  id: string;
  type: "query" | "upload" | "system";
  title: string;
  description?: string;
  timestamp: string;
}

// ─── API response wrappers ────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface ApiHealthResponse {
  status: "ok" | "degraded" | "error";
  version?: string;
  services?: Record<string, "ok" | "error">;
}

// ─── Authentication types ─────────────────────────────────────────────────────

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  age?: number | null;
  pronouns?: string | null;
  institute?: string | null;
  position?: string | null;
  profile_photo_url?: string | null;
  created_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
}

export interface AuthMessageResponse {
  message: string;
}

export interface UpdateProfileRequest {
  name: string;
  age?: number | null;
  pronouns?: string | null;
  institute?: string | null;
  position?: string | null;
}

export interface ApiDashboardStats {
  total_documents: number;
  research_queries: number;
  verified_answers: number;
  abstained_answers: number;
}

export interface ApiConversationSummary {
  id: string;
  title: string;
  is_pinned: boolean;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ApiConversationMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  answer_status?: string | null;
  abstained: boolean;
  metadata: {
    generated_answer?: string;
    retrieved_evidence?: unknown[];
    citations?: unknown[];
    claims?: string[];
    verification_results?: unknown[];
    abstention?: { abstained?: boolean; reason?: string | null };
  };
  created_at: string;
}

export interface ApiConversationDetail {
  id: string;
  title: string;
  is_pinned: boolean;
  created_at: string;
  updated_at: string;
  messages: ApiConversationMessage[];
}
