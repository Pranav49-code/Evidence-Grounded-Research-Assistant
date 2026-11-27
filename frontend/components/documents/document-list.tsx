"use client";

import * as React from "react";
import {
  FileText,
  Search,
  X,
  AlertCircle,
  ChevronRight,
  RotateCcw,
  Trash2,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn, formatFileSize } from "@/lib/utils";
import type { DocumentLibraryItem, DocumentProcessingStatus } from "@/types";
import { DocumentStatusBadge } from "./document-constants";

type StatusFilter = "all" | DocumentProcessingStatus;
type ListViewState = "data" | "loading" | "empty" | "error";

const STATUS_FILTERS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "ready", label: "Ready" },
  { value: "processing", label: "Processing" },
  { value: "failed", label: "Failed" },
];

const LIST_VIEW_STATES: { value: ListViewState; label: string }[] = [
  { value: "data", label: "Sample data" },
  { value: "loading", label: "Loading" },
  { value: "empty", label: "Empty" },
  { value: "error", label: "Error" },
];

function DocumentListSkeleton() {
  return (
    <div className="divide-y divide-border/70" aria-busy="true" aria-label="Loading documents">
      {[0, 1, 2].map((index) => (
        <div key={index} className="flex items-center gap-4 py-4">
          <div className="h-10 w-10 shrink-0 animate-pulse rounded-md bg-muted" />
          <div className="flex-1 space-y-2">
            <div className="h-4 w-2/3 animate-pulse rounded bg-muted" />
            <div className="h-3 w-1/3 animate-pulse rounded bg-muted/80" />
          </div>
          <div className="h-5 w-16 animate-pulse rounded-full bg-muted" />
        </div>
      ))}
    </div>
  );
}

interface DocumentListProps {
  documents: DocumentLibraryItem[];
  onSelectDocument: (doc: DocumentLibraryItem) => void;
  onDeleteDocument?: (doc: DocumentLibraryItem) => void;
}

export function DocumentList({ documents, onSelectDocument, onDeleteDocument }: DocumentListProps) {
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<StatusFilter>("all");
  const [viewState, setViewState] = React.useState<ListViewState>("data");

  const activeDocuments = React.useMemo(
    () => (viewState === "empty" ? [] : documents),
    [viewState, documents]
  );

  const filteredDocuments = React.useMemo(() => {
    const query = search.trim().toLowerCase();
    return activeDocuments.filter((doc) => {
      const matchesStatus = statusFilter === "all" || doc.status === statusFilter;
      if (!matchesStatus) return false;
      if (!query) return true;
      const haystack = `${doc.originalFilename} ${doc.title ?? ""}`.toLowerCase();
      return haystack.includes(query);
    });
  }, [activeDocuments, search, statusFilter]);

  const hasActiveFilters = search.trim().length > 0 || statusFilter !== "all";

  const clearFilters = () => {
    setSearch("");
    setStatusFilter("all");
  };

  return (
    <Card className="shadow-card-sm">
      <CardHeader className="space-y-4 pb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>Documents</CardTitle>
              <Badge variant="outline" className="text-[10px]">
                Sample data
              </Badge>
            </div>
            <CardDescription className="mt-1 text-xs">
              {viewState === "data"
                ? `${filteredDocuments.length} of ${activeDocuments.length} sample ${activeDocuments.length === 1 ? "entry" : "entries"} shown`
                : "Previewing list state"}
            </CardDescription>
          </div>

          {/* Preview list state switcher */}
          <div className="flex flex-wrap items-center gap-1 rounded-md border border-border/80 bg-muted/35 p-1">
            {LIST_VIEW_STATES.map((state) => (
              <button
                key={state.value}
                type="button"
                onClick={() => setViewState(state.value)}
                className={cn(
                  "rounded px-2 py-1 text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  viewState === state.value
                    ? "bg-card text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {state.label}
              </button>
            ))}
          </div>
        </div>

        {/* Search & status filter bar */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by PDF filename…"
              className="h-10 w-full rounded-md border border-input bg-background/70 pl-9 pr-9 text-sm text-foreground placeholder:text-muted-foreground/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
              aria-label="Search documents by filename"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="Clear filename search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-sm p-1 text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div
            role="group"
            aria-label="Filter documents by status"
            className="flex flex-wrap items-center gap-1.5"
          >
            {STATUS_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setStatusFilter(filter.value)}
                aria-pressed={statusFilter === filter.value}
                className={cn(
                  "h-9 rounded-md border px-3 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  statusFilter === filter.value
                    ? "border-primary/40 bg-primary/10 text-primary"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/60 hover:text-foreground"
                )}
              >
                {filter.label}
              </button>
            ))}
          </div>
        </div>
      </CardHeader>

      <CardContent className="pt-0">
        {viewState === "loading" ? (
          <DocumentListSkeleton />
        ) : viewState === "error" ? (
          <div
            role="alert"
            className="flex flex-col items-center justify-center rounded-lg border border-destructive/30 bg-destructive/[0.06] px-4 py-10 text-center"
          >
            <AlertCircle className="h-7 w-7 text-destructive" aria-hidden="true" />
            <p className="mt-3 text-sm font-medium text-foreground">
              Unable to load documents (Preview)
            </p>
            <p className="mt-1 max-w-md text-xs text-muted-foreground">
              This is an error-state preview. Once connected to GET /api/documents, network or server failures will appear here.
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-4"
              onClick={() => setViewState("data")}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Return to sample list
            </Button>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border bg-muted/20 px-4 py-12 text-center">
            <FileText
              className="mx-auto h-7 w-7 text-muted-foreground/60"
              aria-hidden="true"
            />
            <p className="mt-3 text-sm font-medium text-foreground">
              {hasActiveFilters
                ? "No matching documents found"
                : "No documents in your library yet"}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {hasActiveFilters
                ? "Try adjusting your filename search or status filter."
                : "Upload a PDF document above to get started."}
            </p>
            {hasActiveFilters && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="mt-4"
                onClick={clearFilters}
              >
                Clear filters
              </Button>
            )}
          </div>
        ) : (
          <>
            {/* Desktop / tablet table */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                    <th className="py-2.5 pr-4 font-medium">Filename</th>
                    <th className="px-3 py-2.5 font-medium">Type</th>
                    <th className="px-3 py-2.5 font-medium">Size</th>
                    <th className="px-3 py-2.5 font-medium">Uploaded</th>
                    <th className="px-3 py-2.5 font-medium">Status</th>
                    <th className="py-2.5 pl-3 text-right font-medium">
                      <span className="sr-only">Details</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {filteredDocuments.map((doc) => (
                    <tr
                      key={doc.key}
                      onClick={() => onSelectDocument(doc)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          onSelectDocument(doc);
                        }
                      }}
                      tabIndex={0}
                      role="button"
                      aria-label={`View details for ${doc.originalFilename}`}
                      className="group cursor-pointer transition-colors hover:bg-muted/55 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                    >
                      <td className="py-3.5 pr-4">
                        <div className="flex items-center gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border/80 bg-muted text-muted-foreground transition-colors group-hover:border-primary/30 group-hover:text-primary">
                            <FileText className="h-4 w-4" aria-hidden="true" />
                          </div>
                          <div className="min-w-0">
                            <p className="truncate font-medium text-foreground">
                              {doc.originalFilename}
                            </p>
                            {doc.title && (
                              <p className="truncate text-xs text-muted-foreground">
                                {doc.title}
                              </p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3.5">
                        <Badge variant="secondary" className="text-[11px]">
                          {doc.documentType}
                        </Badge>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3.5 text-xs text-muted-foreground">
                        {doc.fileSize !== undefined ? formatFileSize(doc.fileSize) : "—"}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3.5 text-xs text-muted-foreground">
                        {doc.uploadedAt ?? "—"}
                      </td>
                      <td className="px-3 py-3.5">
                        <DocumentStatusBadge status={doc.status} />
                      </td>
                      <td className="py-3.5 pl-3 text-right text-muted-foreground">
                        <div className="flex items-center justify-end gap-2">
                          {onDeleteDocument && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                              aria-label={`Delete ${doc.originalFilename}`}
                              onClick={(event) => {
                                event.stopPropagation();
                                onDeleteDocument(doc);
                              }}
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </Button>
                          )}
                          <ChevronRight
                            className="h-4 w-4 opacity-50 transition-transform group-hover:translate-x-0.5 group-hover:opacity-100"
                            aria-hidden="true"
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile card list */}
            <div className="divide-y divide-border/70 md:hidden">
              {filteredDocuments.map((doc) => (
                <div
                  key={doc.key}
                  className="flex w-full items-start gap-3 py-3.5"
                >
                  <button
                    type="button"
                    onClick={() => onSelectDocument(doc)}
                    className="flex min-w-0 flex-1 items-start gap-3 text-left transition-colors hover:opacity-80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border/80 bg-muted text-muted-foreground">
                      <FileText className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className="truncate text-sm font-medium text-foreground">
                        {doc.originalFilename}
                      </p>
                      {doc.title && (
                        <p className="truncate text-xs text-muted-foreground">
                          {doc.title}
                        </p>
                      )}
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 pt-0.5 text-xs text-muted-foreground">
                        <span>{doc.documentType}</span>
                        {doc.fileSize !== undefined && (
                          <span>· {formatFileSize(doc.fileSize)}</span>
                        )}
                        {doc.uploadedAt && <span>· {doc.uploadedAt}</span>}
                      </div>
                    </div>
                  </button>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <DocumentStatusBadge status={doc.status} />
                    {onDeleteDocument && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                        aria-label={`Delete ${doc.originalFilename}`}
                        onClick={() => onDeleteDocument(doc)}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
