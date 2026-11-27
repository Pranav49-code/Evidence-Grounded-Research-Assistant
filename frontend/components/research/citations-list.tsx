"use client";

import * as React from "react";
import { BookOpen, Link2Off } from "lucide-react";
import type { ApiCitation, EvidenceResponse } from "@/types";

interface CitationsListProps {
  citations: ApiCitation[];
  evidence: EvidenceResponse[];
  onNavigateToEvidence: (chunkId: string) => void;
}

export function CitationsList({
  citations,
  evidence,
  onNavigateToEvidence,
}: CitationsListProps) {
  const evidenceByChunkId = React.useMemo(() => {
    const map = new Map<string, EvidenceResponse>();
    for (const item of evidence) {
      map.set(item.chunk_id, item);
    }
    return map;
  }, [evidence]);

  // Deduplicate repeated chunk_id citations while preserving order
  const uniqueCitations = React.useMemo(() => {
    const seen = new Set<string>();
    const result: ApiCitation[] = [];
    for (const citation of citations) {
      if (!citation.chunk_id || seen.has(citation.chunk_id)) continue;
      seen.add(citation.chunk_id);
      result.push(citation);
    }
    return result;
  }, [citations]);

  return (
    <div className="border-t border-border/70 pt-3">
      <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
        <BookOpen className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
        <span>Citations ({uniqueCitations.length})</span>
      </div>

      {uniqueCitations.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          No citations were attached to this response.
        </p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {uniqueCitations.map((citation) => {
            const matchedEvidence = evidenceByChunkId.get(citation.chunk_id);
            const sourceLabel =
              citation.source ?? matchedEvidence?.source ?? "Unknown source";
            const pageValue =
              citation.page_number ??
              citation.page ??
              matchedEvidence?.page_number ??
              null;

            if (!matchedEvidence) {
              return (
                <span
                  key={citation.chunk_id}
                  title={`Chunk ${citation.chunk_id} was not found in retrieved evidence`}
                  className="inline-flex items-center gap-1.5 rounded-md border border-dashed border-border bg-muted/30 px-2.5 py-1 text-xs text-muted-foreground"
                >
                  <Link2Off className="h-3 w-3 shrink-0" aria-hidden="true" />
                  <span className="max-w-[14rem] truncate">{sourceLabel}</span>
                  {pageValue !== null && <span>· p. {pageValue}</span>}
                  <span className="text-[10px] opacity-80">(unmatched)</span>
                </span>
              );
            }

            return (
              <button
                key={citation.chunk_id}
                type="button"
                onClick={() => onNavigateToEvidence(citation.chunk_id)}
                title={`Jump to evidence chunk ${citation.chunk_id}`}
                className="inline-flex items-center gap-1.5 rounded-md border border-primary/25 bg-primary/[0.06] px-2.5 py-1 text-xs font-medium text-foreground transition-colors hover:border-primary/50 hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="max-w-[14rem] truncate">{sourceLabel}</span>
                {pageValue !== null && (
                  <span className="text-primary">· p. {pageValue}</span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
