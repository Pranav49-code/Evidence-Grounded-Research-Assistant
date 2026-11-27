import type {
  ApiConversationDetail,
  ApiConversationSummary,
  ApiDashboardStats,
  ApiDocument,
  AskRequest,
  AskResponse,
  AuthMessageResponse,
  AuthUser,
  LoginRequest,
  RegisterRequest,
  UpdateProfileRequest,
} from "@/types";

const API_BASE_URL = "";

export class ApiError extends Error {
  constructor(public readonly status: number, message: string, public readonly body?: unknown) {
    super(message);
    this.name = "ApiError";
  }
}

type RequestOptions = Omit<RequestInit, "body"> & { body?: unknown };

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, headers, ...rest } = options;
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", "application/json");
  if (body !== undefined && !isFormData && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      credentials: "include",
      headers: requestHeaders,
      body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Could not reach the ResearchAI service. Check that the backend is running and try again.");
  }
  const contentType = response.headers.get("content-type") ?? "";
  const payload: unknown = contentType.includes("application/json")
    ? await response.json().catch(() => undefined)
    : await response.text().catch(() => "");
  if (!response.ok) {
    const detail = payload && typeof payload === "object" && "detail" in payload
      ? (payload as { detail: unknown }).detail
      : undefined;
    const message = typeof detail === "string" ? detail : `Request failed (${response.status}). Please try again.`;
    throw new ApiError(response.status, message, payload);
  }
  return payload as T;
}

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions) => request<T>(path, { method: "GET", ...options }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) => request<T>(path, { method: "POST", body, ...options }),
  getDocuments: (options?: RequestOptions) => request<ApiDocument[]>("/api/documents", { method: "GET", ...options }),
  getDocument: (documentId: string, options?: RequestOptions) => request<ApiDocument>(`/api/documents/${encodeURIComponent(documentId)}`, { method: "GET", ...options }),
  deleteDocument: (documentId: string, options?: RequestOptions) =>
    request<{ message: string; document_id: string }>(`/api/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
      ...options,
    }),
  uploadDocument: (file: File, options?: RequestOptions) => {
    const form = new FormData();
    form.append("file", file);
    return request<ApiDocument>("/api/documents/upload", { method: "POST", body: form, ...options });
  },
  ask: (body: AskRequest & { conversation_id?: string }, options?: RequestOptions) =>
    request<AskResponse>("/api/ask", { method: "POST", body, ...options }),
  getDashboardStats: (options?: RequestOptions) =>
    request<ApiDashboardStats>("/api/dashboard/stats", { method: "GET", ...options }),
  getConversations: (options?: RequestOptions) =>
    request<ApiConversationSummary[]>("/api/conversations", { method: "GET", ...options }),
  createConversation: (title?: string, options?: RequestOptions) =>
    request<ApiConversationDetail>("/api/conversations", {
      method: "POST",
      body: title ? { title } : {},
      ...options,
    }),
  getConversation: (conversationId: string, options?: RequestOptions) =>
    request<ApiConversationDetail>(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "GET",
      ...options,
    }),
  updateConversation: (
    conversationId: string,
    body: { title?: string; is_pinned?: boolean },
    options?: RequestOptions
  ) =>
    request<ApiConversationSummary>(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "PATCH",
      body,
      ...options,
    }),
  deleteConversation: (conversationId: string, options?: RequestOptions) =>
    request<{ message: string; conversation_id: string }>(
      `/api/conversations/${encodeURIComponent(conversationId)}`,
      { method: "DELETE", ...options }
    ),
  register: (body: RegisterRequest, options?: RequestOptions) =>
    request<AuthUser>("/api/auth/register", { method: "POST", body, ...options }),
  login: (body: LoginRequest, options?: RequestOptions) =>
    request<AuthUser>("/api/auth/login", { method: "POST", body, ...options }),
  logout: (options?: RequestOptions) =>
    request<AuthMessageResponse>("/api/auth/logout", { method: "POST", ...options }),
  me: (options?: RequestOptions) =>
    request<AuthUser>("/api/auth/me", { method: "GET", ...options }),
  updateProfile: (body: UpdateProfileRequest, options?: RequestOptions) =>
    request<AuthUser>("/api/auth/me", { method: "PATCH", body, ...options }),
  uploadProfilePhoto: (file: File, options?: RequestOptions) => {
    const form = new FormData();
    form.append("file", file);
    return request<AuthUser>("/api/auth/me/photo", { method: "POST", body: form, ...options });
  },
  deleteProfilePhoto: (options?: RequestOptions) =>
    request<AuthUser>("/api/auth/me/photo", { method: "DELETE", ...options }),
};

export { API_BASE_URL };
