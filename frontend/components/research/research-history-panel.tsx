"use client";

import * as React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Loader2,
  MessageSquare,
  MoreVertical,
  Pencil,
  Pin,
  PinOff,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { ApiConversationSummary } from "@/types";

function formatRelativeTime(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "";
  const diffMs = Date.now() - parsed.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  if (diffMins < 1) return "Just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays}d ago`;
  return parsed.toLocaleDateString();
}

interface ResearchHistoryPanelProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  conversations: ApiConversationSummary[];
  loading?: boolean;
  activeConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  onNewConversation: () => void;
  onRenameConversation: (conversationId: string, newTitle: string) => Promise<void>;
  onTogglePinConversation: (conversation: ApiConversationSummary) => Promise<void>;
  onDeleteConversation: (conversationId: string) => Promise<void>;
}

export function ResearchHistoryPanel({
  open,
  onOpenChange,
  conversations,
  loading = false,
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onRenameConversation,
  onTogglePinConversation,
  onDeleteConversation,
}: ResearchHistoryPanelProps) {
  const [menuOpenId, setMenuOpenId] = React.useState<string | null>(null);
  const [renamingConv, setRenamingConv] = React.useState<ApiConversationSummary | null>(null);
  const [renameInput, setRenameInput] = React.useState("");
  const [renameError, setRenameError] = React.useState("");
  const [deletingConv, setDeletingConv] = React.useState<ApiConversationSummary | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);

  const pinned = React.useMemo(
    () => conversations.filter((c) => c.is_pinned),
    [conversations]
  );
  const unpinned = React.useMemo(
    () => conversations.filter((c) => !c.is_pinned),
    [conversations]
  );

  React.useEffect(() => {
    if (!menuOpenId) return;
    const handleOutside = () => setMenuOpenId(null);
    document.addEventListener("click", handleOutside);
    return () => document.removeEventListener("click", handleOutside);
  }, [menuOpenId]);

  const handleStartRename = (conv: ApiConversationSummary) => {
    setMenuOpenId(null);
    setRenamingConv(conv);
    setRenameInput(conv.title);
    setRenameError("");
  };

  const handleConfirmRename = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!renamingConv || busyId) return;
    const trimmed = renameInput.trim();
    if (!trimmed) {
      setRenameError("Title cannot be empty.");
      return;
    }
    if (trimmed.length > 120) {
      setRenameError("Title must be 120 characters or fewer.");
      return;
    }
    setBusyId(renamingConv.id);
    setRenameError("");
    try {
      await onRenameConversation(renamingConv.id, trimmed);
      setRenamingConv(null);
    } catch {
      setRenameError("Unable to rename conversation.");
    } finally {
      setBusyId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingConv || busyId) return;
    setBusyId(deletingConv.id);
    try {
      await onDeleteConversation(deletingConv.id);
      setDeletingConv(null);
    } finally {
      setBusyId(null);
    }
  };

  const renderItem = (conversation: ApiConversationSummary) => {
    const isActive = conversation.id === activeConversationId;
    const isMenuOpen = menuOpenId === conversation.id;
    const isBusy = busyId === conversation.id;

    return (
      <div
        key={conversation.id}
        className={cn(
          "group relative flex items-start gap-2 rounded-lg border px-3 py-2.5 transition-colors",
          isActive
            ? "border-primary/40 bg-primary/10 text-foreground"
            : "border-transparent hover:border-border hover:bg-muted/60 text-foreground"
        )}
      >
        <button
          type="button"
          onClick={() => {
            onSelectConversation(conversation.id);
            onOpenChange(false);
          }}
          className="flex min-w-0 flex-1 items-start gap-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
        >
          <MessageSquare
            className={cn(
              "mt-0.5 h-4 w-4 shrink-0",
              isActive ? "text-primary" : "text-muted-foreground"
            )}
            aria-hidden="true"
          />
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
              <p className="truncate text-sm font-medium">{conversation.title}</p>
              {conversation.is_pinned && (
                <Pin
                  className="h-3 w-3 shrink-0 text-primary"
                  aria-label="Pinned"
                />
              )}
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {conversation.message_count}{" "}
              {conversation.message_count === 1 ? "message" : "messages"}
              {conversation.updated_at ? ` · ${formatRelativeTime(conversation.updated_at)}` : ""}
            </p>
          </div>
        </button>

        <div className="relative shrink-0">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={isBusy}
            aria-label={`Manage ${conversation.title}`}
            aria-expanded={isMenuOpen}
            className="h-7 w-7 text-muted-foreground hover:text-foreground"
            onClick={(e) => {
              e.stopPropagation();
              setMenuOpenId((prev) => (prev === conversation.id ? null : conversation.id));
            }}
          >
            {isBusy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <MoreVertical className="h-3.5 w-3.5" />
            )}
          </Button>

          {isMenuOpen && (
            <div
              role="menu"
              onClick={(e) => e.stopPropagation()}
              className="absolute right-0 top-full z-50 mt-1 w-40 rounded-lg border border-border bg-card p-1 text-card-foreground shadow-lg"
            >
              <button
                type="button"
                role="menuitem"
                onClick={() => handleStartRename(conversation)}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-foreground hover:bg-muted"
              >
                <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                Rename
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpenId(null);
                  void onTogglePinConversation(conversation);
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-foreground hover:bg-muted"
              >
                {conversation.is_pinned ? (
                  <>
                    <PinOff className="h-3.5 w-3.5" aria-hidden="true" />
                    Unpin
                  </>
                ) : (
                  <>
                    <Pin className="h-3.5 w-3.5" aria-hidden="true" />
                    Pin
                  </>
                )}
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpenId(null);
                  setDeletingConv(conversation);
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-destructive hover:bg-destructive/10"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Delete
              </button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-950/45 backdrop-blur-[1px] transition-opacity" />
        <Dialog.Content className="fixed inset-y-0 right-0 z-50 flex w-full max-w-sm flex-col border-l border-border bg-card text-card-foreground shadow-card-lg focus:outline-none">
          <div className="flex items-center justify-between border-b border-border px-5 py-4">
            <Dialog.Title className="text-sm font-semibold text-foreground">
              Conversations
            </Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close conversation history">
                <X className="h-4 w-4" />
              </Button>
            </Dialog.Close>
          </div>

          <Dialog.Description className="sr-only">
            Switch between saved research conversations or start a new conversation.
          </Dialog.Description>

          <div className="border-b border-border/70 p-4">
            <Button
              type="button"
              size="sm"
              className="w-full gap-1.5"
              onClick={() => {
                onNewConversation();
                onOpenChange(false);
              }}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              New research conversation
            </Button>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-3">
            {loading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-xs text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading conversations…
              </div>
            ) : conversations.length === 0 ? (
              <p className="py-8 text-center text-xs text-muted-foreground">
                No saved conversations yet. Ask a question to start one.
              </p>
            ) : (
              <>
                {pinned.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Pinned
                    </p>
                    {pinned.map(renderItem)}
                  </div>
                )}
                {unpinned.length > 0 && (
                  <div className="space-y-1.5">
                    {pinned.length > 0 && (
                      <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                        Recent
                      </p>
                    )}
                    {unpinned.map(renderItem)}
                  </div>
                )}
              </>
            )}
          </div>

          {renamingConv && (
            <div className="border-t border-border bg-muted/30 p-4">
              <form onSubmit={handleConfirmRename} className="space-y-2.5">
                <label
                  htmlFor="rename-conversation-input"
                  className="block text-xs font-medium text-foreground"
                >
                  Rename conversation
                </label>
                <input
                  id="rename-conversation-input"
                  type="text"
                  maxLength={120}
                  value={renameInput}
                  onChange={(e) => setRenameInput(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-2.5 py-1.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
                {renameError && (
                  <p role="alert" className="text-xs text-destructive">
                    {renameError}
                  </p>
                )}
                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setRenamingConv(null)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" size="sm" disabled={busyId === renamingConv.id}>
                    Save
                  </Button>
                </div>
              </form>
            </div>
          )}

          {deletingConv && (
            <div className="border-t border-border bg-destructive/5 p-4">
              <p className="text-xs font-medium text-foreground">
                Delete &ldquo;{deletingConv.title}&rdquo;?
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                This removes the conversation and its messages. Your documents remain untouched.
              </p>
              <div className="mt-3 flex justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setDeletingConv(null)}
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  size="sm"
                  disabled={busyId === deletingConv.id}
                  onClick={handleConfirmDelete}
                >
                  Delete
                </Button>
              </div>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
