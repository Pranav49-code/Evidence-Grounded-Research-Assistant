"use client";

import * as React from "react";
import { ChevronDown, ChevronUp, FileText, ArrowUp } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { EvidenceResponse } from "@/types";

const PASSAGE_PREVIEW_LIMIT = 260;

function EvidenceCard({
  item,
  index,
  elementId,
  isHighlighted,
  onReturnToAnswer,
}: {
  item: EvidenceResponse;
  index: number;
  elementId: string;
  isHighlighted: boolean;
  onReturnToAnswer?: () => void;
}) {
  const [expanded, setExpanded] = React.useState(false);
  const isLong = item.text.length > PASSAGE_PREVIEW_LIMIT;
  const displayedText =
    isLong && !expanded
      ? `${item.text.slice(0, PASSAGE_PREVIEW_LIMIT).trimEnd()}…`
      : item.text;

  return (
    <div
      id={elementId}
      tabIndex={-1}
      className={cn(
        "rounded-lg border p-3.5 transition-all focus:outline-none",
        isHighlighted
          ? "border-primary bg-primary/[0.06] ring-2 ring-primary/40"
          : "border-border/80 bg-muted/25 hover:border-border"
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-secondary text-[11px] font-semibold text-secondary-foreground">
            {index + 1}
          </span>
          <FileText className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
          <span className="truncate text-xs font-semibold text-foreground">
            {item.source ?? "Unknown source document"}
          </span>
          {item.page_number !== null && item.page_number !== undefined && (
            <Badge variant="outline" className="text-[10px]">
              p. {item.page_number}
            </Badge>
          )}
        </div>

        <div className="flex items-center gap-2">
          {item.rerank_score !== null && item.rerank_score !== undefined && (
            <span className="text-[11px] text-muted-foreground">
              Score {item.rerank_score.toFixed(3)}
            </span>
          )}
          {isHighlighted && onReturnToAnswer && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={onReturnToAnswer}
              className="h-6 gap-1 px-2 text-[11px] text-primary hover:text-primary"
            >
              <ArrowUp className="h-3 w-3" aria-hidden="true" />
              Back to answer
            </Button>
          )}
        </div>
      </div>

      <p className="mt-2.5 whitespace-pre-wrap text-xs leading-relaxed text-foreground/90">
        {displayedText}
      </p>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-[10px] text-muted-foreground/75">
          chunk: {item.chunk_id}
        </span>

        {isLong && (
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {expanded ? (
              <>
                Show less <ChevronUp className="h-3 w-3" aria-hidden="true" />
              </>
            ) : (
              <>
                Show full passage <ChevronDown className="h-3 w-3" aria-hidden="true" />
              </>
            )}
          </button>
        )}
      </div>
    </div>
  );
}

interface EvidencePanelProps {
  messageId: string;
  evidence: EvidenceResponse[];
  highlightedChunkId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onReturnToAnswer?: () => void;
}

export function EvidencePanel({
  messageId,
  evidence,
  highlightedChunkId,
  open,
  onOpenChange,
  onReturnToAnswer,
}: EvidencePanelProps) {
  return (
    <div className="border-t border-border/70 pt-3">
      <button
        type="button"
        onClick={() => onOpenChange(!open)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 rounded-md py-1 text-left text-xs font-semibold text-foreground transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span>Retrieved Evidence ({evidence.length})</span>
        {open ? (
          <ChevronUp className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div className="mt-2.5 space-y-2.5">
          {evidence.length === 0 ? (
            <p className="rounded-md border border-dashed border-border bg-muted/20 px-3.5 py-4 text-xs text-muted-foreground">
              No evidence passages were retrieved for this response.
            </p>
          ) : (
            evidence.map((item, index) => (
              <EvidenceCard
                key={item.chunk_id}
                item={item}
                index={index}
                elementId={`evidence-${messageId}-${item.chunk_id}`}
                isHighlighted={highlightedChunkId === item.chunk_id}
                onReturnToAnswer={onReturnToAnswer}
              />
            ))
          )}
        </div>
      )}
    </div>
  );
}
