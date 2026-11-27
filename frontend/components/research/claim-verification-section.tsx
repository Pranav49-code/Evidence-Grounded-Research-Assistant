"use client";

import * as React from "react";
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Link2Off,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type {
  ApiCitation,
  ApiVerificationResult,
  EvidenceResponse,
} from "@/types";

function VerdictBadge({ verdict }: { verdict: string }) {
  if (verdict === "SUPPORTED") {
    return (
      <Badge variant="success" className="gap-1 font-mono text-[10px]">
        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
        SUPPORTED
      </Badge>
    );
  }
  if (verdict === "CONTRADICTED") {
    return (
      <Badge variant="destructive" className="gap-1 font-mono text-[10px]">
        <XCircle className="h-3 w-3" aria-hidden="true" />
        CONTRADICTED
      </Badge>
    );
  }
  if (verdict === "NOT_ENOUGH_EVIDENCE") {
    return (
      <Badge variant="warning" className="gap-1 font-mono text-[10px]">
        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
        NOT_ENOUGH_EVIDENCE
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="font-mono text-[10px]">
      {verdict}
    </Badge>
  );
}

function normalizeEvidenceRefs(
  result: ApiVerificationResult
): Array<{ chunkId: string; source?: string | null; page?: number | null }> {
  const refs: Array<{ chunkId: string; source?: string | null; page?: number | null }> = [];
  const seen = new Set<string>();

  if (Array.isArray(result.evidence)) {
    for (const item of result.evidence) {
      if (item?.chunk_id && !seen.has(item.chunk_id)) {
        seen.add(item.chunk_id);
        refs.push({
          chunkId: item.chunk_id,
          source: item.source,
          page: item.page_number ?? item.page ?? null,
        });
      }
    }
  }

  if (Array.isArray(result.evidence_refs)) {
    for (const ref of result.evidence_refs) {
      if (typeof ref === "string") {
        if (ref && !seen.has(ref)) {
          seen.add(ref);
          refs.push({ chunkId: ref });
        }
      } else if (ref && typeof ref === "object" && (ref as ApiCitation).chunk_id) {
        const citation = ref as ApiCitation;
        if (!seen.has(citation.chunk_id)) {
          seen.add(citation.chunk_id);
          refs.push({
            chunkId: citation.chunk_id,
            source: citation.source,
            page: citation.page_number ?? citation.page ?? null,
          });
        }
      }
    }
  }

  return refs;
}

function ClaimRow({
  result,
  evidenceByChunkId,
  onNavigateToEvidence,
}: {
  result: ApiVerificationResult;
  evidenceByChunkId: Map<string, EvidenceResponse>;
  onNavigateToEvidence: (chunkId: string) => void;
}) {
  const [expanded, setExpanded] = React.useState(false);
  const refs = React.useMemo(() => normalizeEvidenceRefs(result), [result]);
  const hasExplanation =
    typeof result.explanation === "string" && result.explanation.trim().length > 0;

  return (
    <div className="rounded-lg border border-border/80 bg-muted/20 p-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <p className="text-xs font-medium leading-5 text-foreground">
          {result.claim}
        </p>
        <div className="flex shrink-0 items-center gap-2">
          <VerdictBadge verdict={result.verdict} />
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            aria-expanded={expanded}
            aria-label={expanded ? "Collapse claim details" : "Expand claim details"}
            className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {expanded ? (
              <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {expanded && (
        <div className="mt-2.5 space-y-2 border-t border-border/60 pt-2.5 text-xs">
          {hasExplanation ? (
            <p className="leading-5 text-muted-foreground">{result.explanation}</p>
          ) : (
            <p className="italic text-muted-foreground/80">
              No verification explanation was provided by the backend.
            </p>
          )}

          {refs.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              <span className="text-[11px] font-medium text-muted-foreground">
                Evidence:
              </span>
              {refs.map((ref) => {
                const matched = evidenceByChunkId.get(ref.chunkId);
                const label = ref.source ?? matched?.source ?? ref.chunkId;
                const page = ref.page ?? matched?.page_number ?? null;

                if (!matched) {
                  return (
                    <span
                      key={ref.chunkId}
                      className="inline-flex items-center gap-1 rounded border border-dashed border-border px-2 py-0.5 text-[11px] text-muted-foreground"
                    >
                      <Link2Off className="h-3 w-3" aria-hidden="true" />
                      <span>{label}</span>
                      <span className="opacity-75">(not in retrieved passages)</span>
                    </span>
                  );
                }

                return (
                  <button
                    key={ref.chunkId}
                    type="button"
                    onClick={() => onNavigateToEvidence(ref.chunkId)}
                    className="inline-flex items-center gap-1 rounded border border-primary/25 bg-primary/[0.06] px-2 py-0.5 text-[11px] font-medium text-foreground transition-colors hover:border-primary/50 hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="max-w-[12rem] truncate">{label}</span>
                    {page !== null && <span className="text-primary">· p. {page}</span>}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

interface ClaimVerificationSectionProps {
  claims: string[];
  verificationResults: ApiVerificationResult[];
  evidence: EvidenceResponse[];
  onNavigateToEvidence: (chunkId: string) => void;
}

export function ClaimVerificationSection({
  claims,
  verificationResults,
  evidence,
  onNavigateToEvidence,
}: ClaimVerificationSectionProps) {
  const [open, setOpen] = React.useState(true);

  const evidenceByChunkId = React.useMemo(() => {
    const map = new Map<string, EvidenceResponse>();
    for (const item of evidence) {
      map.set(item.chunk_id, item);
    }
    return map;
  }, [evidence]);

  const totalItems =
    verificationResults.length > 0 ? verificationResults.length : claims.length;

  return (
    <div className="border-t border-border/70 pt-3">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 rounded-md py-1 text-left text-xs font-semibold text-foreground transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span>Claim Verification ({totalItems})</span>
        {open ? (
          <ChevronUp className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div className="mt-2.5 space-y-2">
          {verificationResults.length > 0 ? (
            verificationResults.map((result, index) => (
              <ClaimRow
                key={`${index}-${result.claim}`}
                result={result}
                evidenceByChunkId={evidenceByChunkId}
                onNavigateToEvidence={onNavigateToEvidence}
              />
            ))
          ) : claims.length > 0 ? (
            claims.map((claim, index) => (
              <div
                key={`${index}-${claim}`}
                className="flex items-start justify-between gap-3 rounded-lg border border-border/80 bg-muted/20 p-3"
              >
                <p className="text-xs font-medium leading-5 text-foreground">
                  {claim}
                </p>
                <Badge variant="outline" className="shrink-0 text-[10px]">
                  Unverified
                </Badge>
              </div>
            ))
          ) : (
            <p className="rounded-md border border-dashed border-border bg-muted/20 px-3.5 py-4 text-xs text-muted-foreground">
              No extracted claims or verification results are available for this response.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
