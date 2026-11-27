"use client";

import * as React from "react";
import { History, Plus, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import type {
  ApiConversationMessage,
  ApiConversationSummary,
  ChatMessage,
} from "@/types";
import { ResearchWelcome } from "./research-welcome";
import { ResearchMessageItem, ThinkingIndicator } from "./research-message";
import { QuestionComposer } from "./question-composer";
import { ResearchHistoryPanel } from "./research-history-panel";
import { apiClient, ApiError } from "@/lib/api";

function mapApiMessage(msg: ApiConversationMessage): ChatMessage {
  if (msg.role === "user") {
    return {
      id: msg.id,
      role: "user",
      content: msg.content,
      timestamp: msg.created_at,
      messageStatus: "complete",
    };
  }
  const meta = msg.metadata ?? {};
  return {
    id: msg.id,
    role: "assistant",
    content: msg.content,
    generatedAnswer: meta.generated_answer,
    answerStatus: (msg.answer_status ?? undefined) as ChatMessage["answerStatus"],
    abstention: meta.abstention
      ? {
          abstained: Boolean(meta.abstention.abstained),
          reason: meta.abstention.reason ?? undefined,
        }
      : undefined,
    retrievedEvidence: meta.retrieved_evidence as ChatMessage["retrievedEvidence"],
    citations: meta.citations as ChatMessage["citations"],
    claims: meta.claims,
    verificationResults: meta.verification_results as ChatMessage["verificationResults"],
    timestamp: msg.created_at,
    messageStatus: "complete",
  };
}

export function ResearchPage() {
  const inputRef = React.useRef<HTMLTextAreaElement>(null);
  const scrollEndRef = React.useRef<HTMLDivElement>(null);
  const requestController = React.useRef<AbortController | null>(null);

  const [conversations, setConversations] = React.useState<ApiConversationSummary[]>([]);
  const [conversationsLoading, setConversationsLoading] = React.useState(true);
  const [activeConversationId, setActiveConversationId] = React.useState<string | null>(null);
  const [activeMessages, setActiveMessages] = React.useState<ChatMessage[]>([]);
  const [draft, setDraft] = React.useState("");
  const [isThinking, setIsThinking] = React.useState(false);
  const [historyOpen, setHistoryOpen] = React.useState(false);
  const [requestError, setRequestError] = React.useState("");

  const loadConversations = React.useCallback(async () => {
    try {
      const list = await apiClient.getConversations();
      setConversations(list);
    } catch {
      // Keep existing list on transient refresh failure
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadConversations();
    return () => {
      requestController.current?.abort();
    };
  }, [loadConversations]);

  React.useEffect(() => {
    if (activeMessages.length > 0 || isThinking) {
      scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [activeMessages.length, isThinking]);

  const clearThinkingTimer = React.useCallback(() => {
    requestController.current?.abort();
    requestController.current = null;
    setIsThinking(false);
  }, []);

  const handleSelectSuggestion = (question: string) => {
    setDraft(question);
    inputRef.current?.focus();
  };

  const handleNewConversation = () => {
    clearThinkingTimer();
    setActiveConversationId(null);
    setActiveMessages([]);
    setRequestError("");
    setDraft("");
    inputRef.current?.focus();
  };

  const handleSelectConversation = React.useCallback(async (conversationId: string) => {
    clearThinkingTimer();
    setRequestError("");
    setActiveConversationId(conversationId);
    try {
      const detail = await apiClient.getConversation(conversationId);
      setActiveMessages(detail.messages.map(mapApiMessage));
    } catch (reason: unknown) {
      setRequestError(
        reason instanceof ApiError ? reason.message : "Unable to load conversation."
      );
    }
  }, [clearThinkingTimer]);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const convParam = new URLSearchParams(window.location.search).get("conversation");
    if (convParam) {
      void handleSelectConversation(convParam);
    }
  }, [handleSelectConversation]);

  const handleRenameConversation = async (conversationId: string, newTitle: string) => {
    const updated = await apiClient.updateConversation(conversationId, { title: newTitle });
    setConversations((prev) =>
      prev.map((c) => (c.id === conversationId ? updated : c))
    );
  };

  const handleTogglePinConversation = async (conversation: ApiConversationSummary) => {
    const updated = await apiClient.updateConversation(conversation.id, {
      is_pinned: !conversation.is_pinned,
    });
    setConversations((prev) => {
      const next = prev.map((c) => (c.id === conversation.id ? updated : c));
      return next.sort((a, b) => {
        if (a.is_pinned !== b.is_pinned) return a.is_pinned ? -1 : 1;
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
      });
    });
  };

  const handleDeleteConversation = async (conversationId: string) => {
    await apiClient.deleteConversation(conversationId);
    setConversations((prev) => prev.filter((c) => c.id !== conversationId));
    if (activeConversationId === conversationId) {
      setActiveConversationId(null);
      setActiveMessages([]);
    }
  };

  const handleSubmit = async () => {
    const trimmed = draft.trim();
    if (!trimmed || isThinking) return;

    const userMessage: ChatMessage = {
      id: `pending-user-${Date.now()}`,
      role: "user",
      content: trimmed,
      messageStatus: "sending",
    };

    setRequestError("");
    setDraft("");
    setIsThinking(true);
    setActiveMessages((prev) => [...prev, userMessage]);

    const controller = new AbortController();
    requestController.current = controller;

    try {
      let targetConversationId = activeConversationId;
      if (!targetConversationId) {
        const derivedTitle =
          trimmed.length > 60 ? `${trimmed.slice(0, 57)}...` : trimmed;
        const created = await apiClient.createConversation(derivedTitle, {
          signal: controller.signal,
        });
        targetConversationId = created.id;
        setActiveConversationId(created.id);
        setConversations((prev) => [
          {
            id: created.id,
            title: created.title,
            is_pinned: created.is_pinned,
            message_count: 0,
            created_at: created.created_at,
            updated_at: created.updated_at,
          },
          ...prev,
        ]);
      }

      const response = await apiClient.ask(
        { question: trimmed, conversation_id: targetConversationId },
        { signal: controller.signal }
      );
      if (controller.signal.aborted) return;

      const assistantMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: response.answer,
        generatedAnswer: response.generated_answer,
        answerStatus: response.status as ChatMessage["answerStatus"],
        abstention: response.abstention,
        retrievedEvidence: response.retrieved_evidence,
        citations: response.citations,
        claims: response.claims,
        verificationResults: response.verification_results,
        timestamp: new Date().toISOString(),
        messageStatus: "complete",
      };

      setActiveMessages((prev) => [
        ...prev.map((m) =>
          m.id === userMessage.id ? { ...m, messageStatus: "complete" as const } : m
        ),
        assistantMessage,
      ]);
      void loadConversations();
    } catch (reason: unknown) {
      if (controller.signal.aborted) return;
      setActiveMessages((prev) => prev.filter((m) => m.id !== userMessage.id));
      setDraft(trimmed);
      if (reason instanceof ApiError && reason.status >= 500) {
        console.error("Question processing failed with a server error:", reason);
        setRequestError("Something went wrong while processing your question. Please try asking again.");
      } else if (reason instanceof ApiError) {
        setRequestError(reason.message);
      } else {
        console.error("Question processing failed unexpectedly:", reason);
        setRequestError("Something went wrong while processing your question. Please try asking again.");
      }
    } finally {
      if (requestController.current === controller) {
        requestController.current = null;
        setIsThinking(false);
      }
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* Workspace top bar */}
      <div className="shrink-0 border-b border-border/80 bg-background/85 px-4 py-3 backdrop-blur-sm sm:px-6">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md border border-primary/20 bg-primary/10 text-primary">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-foreground">
                Research Assistant
              </h2>
              <p className="text-xs text-muted-foreground">
                Ask questions grounded in your document library
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => setHistoryOpen(true)}
            >
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Conversations</span>
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={handleNewConversation}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>New chat</span>
            </Button>
          </div>
        </div>
      </div>

      {/* Main conversation scroll area */}
      <div
        className="flex-1 overflow-y-auto py-6"
        aria-label="Research conversation"
      >
        {requestError && (
          <div
            role="alert"
            className="mx-auto mb-4 max-w-3xl px-4 text-sm text-destructive"
          >
            {requestError} Your question is still in the composer and can be submitted again.
          </div>
        )}
        {activeMessages.length === 0 && !isThinking ? (
          <ResearchWelcome onSelectSuggestion={handleSelectSuggestion} />
        ) : (
          <div className="space-y-5">
            {activeMessages.map((message) => (
              <ResearchMessageItem key={message.id} message={message} />
            ))}
            {isThinking && <ThinkingIndicator />}
            <div ref={scrollEndRef} />
          </div>
        )}
      </div>

      {/* Anchored question composer */}
      <QuestionComposer
        value={draft}
        onChange={setDraft}
        onSubmit={handleSubmit}
        isLoading={isThinking}
        inputRef={inputRef}
      />

      {/* Collapsible conversation history drawer */}
      <ResearchHistoryPanel
        open={historyOpen}
        onOpenChange={setHistoryOpen}
        conversations={conversations}
        loading={conversationsLoading}
        activeConversationId={activeConversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
        onRenameConversation={handleRenameConversation}
        onTogglePinConversation={handleTogglePinConversation}
        onDeleteConversation={handleDeleteConversation}
      />
    </div>
  );
}
