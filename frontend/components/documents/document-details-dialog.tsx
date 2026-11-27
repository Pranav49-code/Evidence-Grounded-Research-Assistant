"use client";

import * as Dialog from "@radix-ui/react-dialog";
import * as React from "react";
import { FileText, X, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { formatFileSize } from "@/lib/utils";
import type { DocumentLibraryItem } from "@/types";
import { DocumentStatusBadge } from "./document-constants";
import { apiClient, ApiError } from "@/lib/api";
import type { ApiDocument } from "@/types";

interface DocumentDetailsDialogProps {
  document: DocumentLibraryItem | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function DetailRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="text-right text-sm font-medium text-foreground break-all">{value}</dd>
    </div>
  );
}

export function DocumentDetailsDialog({
  document,
  open,
  onOpenChange,
}: DocumentDetailsDialogProps) {
  const [details, setDetails] = React.useState<ApiDocument | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState("");
  React.useEffect(() => {
    if (!open || !document?.documentId) return;
    const controller = new AbortController();
    setLoading(true); setError(""); setDetails(null);
    apiClient.getDocument(document.documentId, { signal: controller.signal }).then(setDetails).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof ApiError ? reason.message : "Unable to load document details.");
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [open, document?.documentId]);
  if (!document) return null;

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-950/45 backdrop-blur-[1px] transition-opacity" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border bg-card p-6 text-card-foreground shadow-card-lg focus:outline-none">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-border bg-muted text-primary">
                <FileText className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <Dialog.Title className="truncate text-base font-semibold leading-snug text-foreground">
                  {details?.original_filename ?? document.originalFilename}
                </Dialog.Title>
                <Dialog.Description className="mt-0.5 truncate text-xs text-muted-foreground">
                  Document metadata and ingestion status
                </Dialog.Description>
              </div>
            </div>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close document details" className="shrink-0">
                <X className="h-4 w-4" />
              </Button>
            </Dialog.Close>
          </div>

          <Separator className="my-4" />

          {loading ? <div className="flex items-center gap-2 py-8 text-sm text-muted-foreground" role="status"><Loader2 className="h-4 w-4 animate-spin"/>Loading document details…</div> : error ? <p role="alert" className="py-6 text-sm text-destructive">{error}</p> : <dl className="divide-y divide-border/70">
            <DetailRow label="Original filename" value={details?.original_filename ?? document.originalFilename} />
            <DetailRow
              label="Processing status"
              value={<DocumentStatusBadge status={details?.status ?? document.status} />}
            />
            {details && <DetailRow label="File size" value={formatFileSize(details.file_size)} />}
            {details && <DetailRow label="Created" value={details.created_at} />}
            {details && <DetailRow label="Updated" value={details.updated_at} />}
            {details && (
              <DetailRow label="Chunks" value={`${details.chunk_count} chunks`} />
            )}
            {details && (
              <DetailRow
                label="Document ID"
                value={<span className="font-mono text-xs">{details.document_id}</span>}
              />
            )}
          </dl>}

          <div className="mt-5 flex justify-end">
            <Dialog.Close asChild>
              <Button variant="outline" size="sm">
                Close
              </Button>
            </Dialog.Close>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
