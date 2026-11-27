"use client";

import { ArrowUpRight, Sparkles } from "lucide-react";
import { SUGGESTED_RESEARCH_QUESTIONS } from "./research-constants";

interface ResearchWelcomeProps {
  onSelectSuggestion: (question: string) => void;
}

export function ResearchWelcome({ onSelectSuggestion }: ResearchWelcomeProps) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col items-center justify-center px-4 py-8 text-center sm:py-12">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-primary/20 bg-primary/10 text-primary shadow-card-sm">
        <Sparkles className="h-5 w-5" aria-hidden="true" />
      </div>

      <h3 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
        What would you like to research?
      </h3>
      <p className="mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
        Ask questions about your research documents and explore answers supported by evidence.
      </p>

      <div
        className="mt-7 grid w-full grid-cols-1 gap-3 text-left sm:grid-cols-2"
        role="list"
        aria-label="Suggested research questions"
      >
        {SUGGESTED_RESEARCH_QUESTIONS.map((question) => (
          <button
            key={question}
            type="button"
            role="listitem"
            onClick={() => onSelectSuggestion(question)}
            className="group flex items-start justify-between gap-3 rounded-lg border border-border bg-card p-4 text-left shadow-card-sm transition-all hover:border-primary/40 hover:bg-primary/[0.03] hover:shadow-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          >
            <span className="text-sm font-medium leading-snug text-foreground group-hover:text-primary">
              {question}
            </span>
            <ArrowUpRight
              className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground/70 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary"
              aria-hidden="true"
            />
          </button>
        ))}
      </div>
    </div>
  );
}
