"use client";

import * as React from "react";
import { ArrowUp, Library, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";

interface QuestionComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isLoading: boolean;
  inputRef?: React.RefObject<HTMLTextAreaElement>;
}

export function QuestionComposer({
  value,
  onChange,
  onSubmit,
  isLoading,
  inputRef,
}: QuestionComposerProps) {
  const canSubmit = value.trim().length > 0 && !isLoading;

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      if (canSubmit) {
        onSubmit();
      }
    }
  };

  return (
    <div className="border-t border-border/80 bg-background/95 px-4 py-3 backdrop-blur-sm sm:px-6">
      <div className="mx-auto max-w-3xl space-y-2">
        <p className="px-1 text-xs text-muted-foreground">
          If an error occurs, rerun your question or double-check the generated answer.
        </p>
        <div className="rounded-xl border border-input bg-card shadow-card-sm transition-shadow focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-background">
          <textarea
            ref={inputRef}
            id="research-question-input"
            value={value}
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={handleKeyDown}
            rows={2}
            placeholder="Ask a research question about your documents…"
            aria-label="Research question input"
            disabled={isLoading}
            className="max-h-40 min-h-[3.5rem] w-full resize-y rounded-t-xl bg-transparent px-4 pt-3 pb-2 text-sm leading-6 text-foreground placeholder:text-muted-foreground/80 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          />

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 px-3 py-2">
            {/* Document context readiness area */}
            <div
              className="flex items-center gap-1.5 text-xs text-muted-foreground"
              title="No document selection is active; this question searches all ready documents"
            >
              <Library className="h-3.5 w-3.5 shrink-0 text-primary/80" aria-hidden="true" />
              <span className="truncate">
                Document context: All ready documents
              </span>
            </div>

            <div className="flex items-center gap-2.5">
              <span className="hidden text-[11px] text-muted-foreground/80 sm:inline">
                Enter to send · Shift + Enter for new line
              </span>
              <Button
                type="button"
                size="sm"
                onClick={onSubmit}
                disabled={!canSubmit}
                aria-label="Send research question"
                className="h-8 gap-1.5 px-3"
              >
                {isLoading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Send</span>
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
