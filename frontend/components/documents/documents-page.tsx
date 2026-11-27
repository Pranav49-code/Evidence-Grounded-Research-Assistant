"use client";

import * as React from "react";
import { AlertCircle, CheckCircle2, Loader2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { DocumentLibraryItem } from "@/types";
import { apiClient, ApiError } from "@/lib/api";
import { DocumentOverview } from "./document-overview";
import { PdfUploadCard } from "./pdf-upload-card";
import { DocumentList } from "./document-list";
import { DocumentDetailsDialog } from "./document-details-dialog";

export function DocumentsPage() {
  const [selectedDocument, setSelectedDocument] = React.useState<DocumentLibraryItem | null>(null);
  const [documents, setDocuments] = React.useState<DocumentLibraryItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const [reloadKey, setReloadKey] = React.useState(0);
  const [documentToDelete, setDocumentToDelete] = React.useState<DocumentLibraryItem | null>(null);
  const [deleting, setDeleting] = React.useState(false);
  const [deleteError, setDeleteError] = React.useState("");
  const [deleteSuccess, setDeleteSuccess] = React.useState("");
  const handledDeepLinkRef = React.useRef(false);

  const handleConfirmDelete = async () => {
    if (!documentToDelete) return;
    const targetId = documentToDelete.documentId ?? documentToDelete.key;
    setDeleting(true);
    setDeleteError("");
    setDeleteSuccess("");
    try {
      await apiClient.deleteDocument(targetId);
      const deletedName = documentToDelete.originalFilename;
      if (selectedDocument?.documentId === documentToDelete.documentId) {
        setSelectedDocument(null);
      }
      setDocumentToDelete(null);
      setDeleteSuccess(`Deleted "${deletedName}" from your library.`);
      setReloadKey((key) => key + 1);
    } catch (reason: unknown) {
      setDeleteError(
        reason instanceof ApiError ? reason.message : "Unable to delete document."
      );
    } finally {
      setDeleting(false);
    }
  };

  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    apiClient.getDocuments({ signal: controller.signal }).then((records) => {
      const mapped: DocumentLibraryItem[] = records.map((record) => ({
        key: record.document_id,
        documentId: record.document_id,
        originalFilename: record.original_filename,
        storedFilename: record.stored_filename,
        title: record.original_filename.replace(/\.pdf$/i, ""),
        documentType: "PDF",
        fileSize: record.file_size,
        uploadedAt: record.created_at,
        updatedAt: record.updated_at,
        status: record.status,
        chunkCount: record.chunk_count,
      }));
      setDocuments(mapped);

      if (!handledDeepLinkRef.current && typeof window !== "undefined") {
        handledDeepLinkRef.current = true;
        const docParam = new URLSearchParams(window.location.search).get("document");
        if (docParam) {
          const match = mapped.find((item) => item.documentId === docParam);
          if (match) {
            setSelectedDocument(match);
          }
        }
      }
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof ApiError ? reason.message : "Unable to load documents.");
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reloadKey]);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-6 lg:px-9">
      {/* Header */}
      <div className="space-y-1">
        <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[1.75rem]">
          Document Library
        </h2>
        <p className="text-sm text-muted-foreground">
          Manage your research papers and source documents in one place.
        </p>
      </div>

      {/* Overview summary cards */}
      <DocumentOverview documents={documents} loading={loading} />

      {/* PDF upload interface */}
      <PdfUploadCard onUploaded={() => {
        setDeleteSuccess("");
        setDeleteError("");
        setReloadKey((key) => key + 1);
      }} />

      {deleteSuccess && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{deleteSuccess}</span>
        </div>
      )}

      {deleteError && !documentToDelete && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{deleteError}</span>
        </div>
      )}

      {/* Document list */}
      {loading ? <div className="flex items-center justify-center gap-2 rounded-lg border border-border bg-card p-10 text-sm text-muted-foreground" role="status"><Loader2 className="h-4 w-4 animate-spin" />Loading documents…</div> : error ? <div className="flex flex-col items-center gap-3 rounded-lg border border-destructive/30 bg-card p-8 text-center" role="alert"><AlertCircle className="h-5 w-5 text-destructive" /><p className="text-sm">{error}</p><Button variant="outline" size="sm" onClick={() => setReloadKey((key) => key + 1)}><RefreshCw className="h-3.5 w-3.5" />Retry</Button></div> : <DocumentList
        documents={documents}
        onSelectDocument={(doc) => setSelectedDocument(doc)}
        onDeleteDocument={(doc) => {
          setDeleteError("");
          setDeleteSuccess("");
          setDocumentToDelete(doc);
        }}
      />}

      {/* Document details modal */}
      <DocumentDetailsDialog
        document={selectedDocument}
        open={selectedDocument !== null}
        onOpenChange={(open) => {
          if (!open) setSelectedDocument(null);
        }}
      />

      {/* Delete confirmation dialog */}
      {documentToDelete && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-doc-title"
          aria-describedby="delete-doc-desc"
        >
          <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-lg">
            <h3 id="delete-doc-title" className="text-base font-semibold text-foreground">
              Delete document
            </h3>
            <p id="delete-doc-desc" className="mt-2 text-sm text-muted-foreground">
              Are you sure you want to delete{" "}
              <span className="font-medium text-foreground">
                {documentToDelete.originalFilename}
              </span>
              ? This will permanently remove the PDF file and its indexed vectors.
            </p>
            {deleteError && (
              <p role="alert" className="mt-3 text-sm text-destructive">
                {deleteError}
              </p>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={deleting}
                onClick={() => {
                  setDocumentToDelete(null);
                  setDeleteError("");
                }}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                disabled={deleting}
                onClick={handleConfirmDelete}
              >
                {deleting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
                    Deleting…
                  </>
                ) : (
                  "Delete"
                )}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
