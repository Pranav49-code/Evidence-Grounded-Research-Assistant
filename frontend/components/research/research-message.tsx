"use client";

import * as React from "react";
import { FlaskConical, ShieldCheck, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ChatMessage, ResearchAnswerStatus } from "@/types";
import { CitationsList } from "./citations-list";
import { ClaimVerificationSection } from "./claim-verification-section";
import { EvidencePanel } from "./evidence-panel";
import { GeneratedAnswerDisclosure } from "./generated-answer-disclosure";

function renderInlineFormatting(text: string): React.ReactNode[] {
  // Supports **bold** and `inline code` without dangerouslySetInnerHTML
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, index) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong key={index} className="font-semibold text-foreground">
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code
          key={index}
          className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={index}>{token}</React.Fragment>;
  });
}

function StructuredMessageContent({ content }: { content: string }) {
  const blocks = content.split(/\n\n+/);

  return (
    <div className="space-y-3 text-sm leading-6 text-foreground/95">
      {blocks.map((block, blockIndex) => {
        const lines = block.split("\n").filter((line) => line.trim().length > 0);
        if (lines.length === 0) return null;

        const isBulletList = lines.every((line) => /^[-*]\s+/.test(line.trim()));
        if (isBulletList) {
          return (
            <ul key={blockIndex} className="list-disc space-y-1.5 pl-5">
              {lines.map((line, lineIndex) => (
                <li key={lineIndex}>
                  {renderInlineFormatting(line.trim().replace(/^[-*]\s+/, ""))}
                </li>
              ))}
            </ul>
          );
        }

        const isOrderedList = lines.every((line) => /^\d+\.\s+/.test(line.trim()));
        if (isOrderedList) {
          return (
            <ol key={blockIndex} className="list-decimal space-y-1.5 pl-5">
              {lines.map((line, lineIndex) => (
                <li key={lineIndex}>
                  {renderInlineFormatting(line.trim().replace(/^\d+\.\s+/, ""))}
                </li>
              ))}
            </ol>
          );
        }

        return (
          <p key={blockIndex} className="whitespace-pre-wrap">
            {renderInlineFormatting(block)}
          </p>
        );
      })}
    </div>
  );
}

function AnswerStatusBadge({ status }: { status: ResearchAnswerStatus }) {
  if (status === "VERIFIED") {
    return (
      <Badge variant="success" className="gap-1">
        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
        Verified Answer
      </Badge>
    );
  }
  return (
    <Badge variant="warning" className="gap-1">
      <ShieldAlert className="h-3 w-3" aria-hidden="true" />
      Abstained
    </Badge>
  );
}

export function ThinkingIndicator() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="mx-auto flex w-full max-w-3xl items-start gap-3 px-4 py-3"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <FlaskConical className="h-4 w-4" aria-hidden="true" />
      </div>
      <div className="flex-1 rounded-xl border border-border/80 bg-card px-4 py-3 shadow-card-sm">
        <div className="flex items-center gap-2.5 text-sm text-muted-foreground">
          <span className="flex items-center gap-1" aria-hidden="true">
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.3s] motion-reduce:animate-none" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.15s] motion-reduce:animate-none" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary motion-reduce:animate-none" />
          </span>
          <span>ResearchAI is analysing your question...</span>
        </div>
      </div>
    </div>
  );
}

export function ResearchMessageItem({ message }: { message: ChatMessage }) {
  const [evidenceOpen, setEvidenceOpen] = React.useState(false);
  const [highlightedChunkId, setHighlightedChunkId] = React.useState<string | null>(
    null
  );
  const highlightTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  React.useEffect(() => {
    return () => {
      if (highlightTimerRef.current !== null) {
        clearTimeout(highlightTimerRef.current);
      }
    };
  }, []);

  if (message.role === "user") {
    return (
      <div className="mx-auto flex w-full max-w-3xl justify-end px-4">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm border border-primary/20 bg-primary/10 px-4 py-3 text-sm leading-6 text-foreground shadow-card-sm sm:max-w-xl">
          <p className="whitespace-pre-wrap">{message.content}</p>
          {(message.timestamp || message.isDemo) && (
            <div className="mt-1.5 flex items-center justify-end gap-2 text-[11px] text-muted-foreground">
              {message.isDemo && <span>Demo prompt</span>}
              {message.timestamp && <span>{message.timestamp}</span>}
            </div>
          )}
        </div>
      </div>
    );
  }

  const evidence = message.retrievedEvidence ?? [];
  const citations = message.citations ?? [];
  const claims = message.claims ?? [];
  const verificationResults = message.verificationResults ?? [];
  const hasStructuredInspection =
    message.answerStatus !== undefined ||
    message.retrievedEvidence !== undefined ||
    message.citations !== undefined ||
    message.claims !== undefined ||
    message.verificationResults !== undefined ||
    message.generatedAnswer !== undefined;

  const handleNavigateToEvidence = (chunkId: string) => {
    const exists = evidence.some((item) => item.chunk_id === chunkId);
    if (!exists) return;

    setEvidenceOpen(true);
    setHighlightedChunkId(chunkId);

    if (highlightTimerRef.current !== null) {
      clearTimeout(highlightTimerRef.current);
    }
    highlightTimerRef.current = setTimeout(() => {
      setHighlightedChunkId(null);
      highlightTimerRef.current = null;
    }, 3200);

    requestAnimationFrame(() => {
      const target = document.getElementById(`evidence-${message.id}-${chunkId}`);
      target?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      target?.focus({ preventScroll: true });
    });
  };

  const handleReturnToAnswer = () => {
    const answerEl = document.getElementById(`answer-${message.id}`);
    answerEl?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };

  return (
    <div className="mx-auto flex w-full max-w-3xl items-start gap-3 px-4">
      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <FlaskConical className="h-4 w-4" aria-hidden="true" />
      </div>

      <article
        id={`answer-${message.id}`}
        aria-label="ResearchAI response"
        className="min-w-0 flex-1 space-y-3.5 rounded-xl border border-border/80 bg-card p-4 shadow-card-sm sm:p-5"
      >
        {/* Header & overall verification status */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold tracking-tight text-foreground">
              ResearchAI
            </span>
            {message.isDemo && (
              <Badge variant="outline" className="text-[10px]">
                Demo preview
              </Badge>
            )}
          </div>
          {message.answerStatus && (
            <AnswerStatusBadge status={message.answerStatus} />
          )}
        </div>

        {/* Abstained explanation callout */}
        {message.answerStatus === "ABSTAINED" && (
          <div className="flex items-start gap-2.5 rounded-md border border-amber-500/30 bg-amber-500/[0.08] px-3.5 py-2.5 text-xs leading-5 text-amber-900 dark:text-amber-200">
            <ShieldAlert
              className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400"
              aria-hidden="true"
            />
            <div>
              <span className="font-semibold">
                System abstained — insufficient evidence for a verified answer.{" "}
              </span>
              <span>
                {message.abstention?.reason ??
                  "The available documents did not provide enough verifiable support to answer reliably."}
              </span>
            </div>
          </div>
        )}

        {/* Final answer body */}
        <StructuredMessageContent content={message.content} />

        {/* Structured Evidence, Citations, Claim Verification & Original Generated Answer */}
        {hasStructuredInspection && (
          <div className="space-y-3">
            <CitationsList
              citations={citations}
              evidence={evidence}
              onNavigateToEvidence={handleNavigateToEvidence}
            />

            <ClaimVerificationSection
              claims={claims}
              verificationResults={verificationResults}
              evidence={evidence}
              onNavigateToEvidence={handleNavigateToEvidence}
            />

            <EvidencePanel
              messageId={message.id}
              evidence={evidence}
              highlightedChunkId={highlightedChunkId}
              open={evidenceOpen}
              onOpenChange={setEvidenceOpen}
              onReturnToAnswer={handleReturnToAnswer}
            />

            {message.generatedAnswer && (
              <GeneratedAnswerDisclosure generatedAnswer={message.generatedAnswer} />
            )}
          </div>
        )}

        {/* Message metadata footer */}
        {(message.timestamp || message.messageStatus === "demo") && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2.5 text-[11px] text-muted-foreground">
            <span>
              {message.messageStatus === "demo"
                ? "Frontend UI preview only — not connected to RAG backend"
                : "Response ready"}
            </span>
            {message.timestamp && <span>{message.timestamp}</span>}
          </div>
        )}
      </article>
    </div>
  );
}
