"use client";

import * as React from "react";
import { ChevronDown, ChevronUp, FileWarning } from "lucide-react";

interface GeneratedAnswerDisclosureProps {
  generatedAnswer: string;
}

export function GeneratedAnswerDisclosure({
  generatedAnswer,
}: GeneratedAnswerDisclosureProps) {
  const [open, setOpen] = React.useState(false);

  if (!generatedAnswer.trim()) return null;

  return (
    <div className="border-t border-border/70 pt-3">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 rounded-md py-1 text-left text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span>Original Generated Answer (Unverified Draft)</span>
        {open ? (
          <ChevronUp className="h-4 w-4" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-4 w-4" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div className="mt-2.5 space-y-2 rounded-lg border border-dashed border-border bg-muted/30 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
            <FileWarning className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Raw LLM output before claim verification and abstention checks. Do not treat as verified.
            </span>
          </div>
          <p className="whitespace-pre-wrap text-xs leading-relaxed text-muted-foreground">
            {generatedAnswer}
          </p>
        </div>
      )}
    </div>
  );
}
