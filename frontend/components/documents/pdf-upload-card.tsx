"use client";

import * as React from "react";
import { AlertCircle, CheckCircle2, FileText, Loader2, Upload, X } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { cn, formatFileSize } from "@/lib/utils";
import { apiClient, ApiError } from "@/lib/api";
import type { ApiDocument } from "@/types";
import { validatePdfFile } from "./document-constants";

export function PdfUploadCard({ onUploaded }: { onUploaded: (document: ApiDocument) => void }) {
  const inputRef = React.useRef<HTMLInputElement>(null);
  const lock = React.useRef(false);
  const [file, setFile] = React.useState<File | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState("");
  const [success, setSuccess] = React.useState<ApiDocument | null>(null);

  const select = (candidate: File | undefined) => {
    if (!candidate) return;
    const message = validatePdfFile(candidate);
    setError(message ?? "");
    setSuccess(null);
    if (message) return;
    setFile(candidate);
  };

  const upload = async () => {
    if (!file || lock.current) return;
    lock.current = true;
    setBusy(true); setError("");
    try {
      const document = await apiClient.uploadDocument(file);
      setSuccess(document); setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      onUploaded(document);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status >= 500) {
        console.error("Document upload failed with a server error:", reason);
        setError("Something went wrong while uploading your document. Please try uploading it again.");
      } else if (reason instanceof ApiError) {
        setError(reason.message);
      } else {
        console.error("Document upload failed unexpectedly:", reason);
        setError("Something went wrong while uploading your document. Please try uploading it again.");
      }
    } finally { setBusy(false); lock.current = false; }
  };

  return <Card className="border-border/90 shadow-card-sm">
    <CardHeader className="pb-4">
      <div className="flex flex-wrap items-center justify-between gap-2"><CardTitle>Upload Research PDF</CardTitle><span className="text-xs text-muted-foreground">PDF only · Max 20 MiB · Single file</span></div>
      <CardDescription>Upload a PDF to ingest and add it to your research library.</CardDescription>
    </CardHeader>
    <CardContent className="space-y-4">
      <input ref={inputRef} type="file" accept=".pdf,application/pdf" className="sr-only" aria-label="Choose a PDF file" disabled={busy} onChange={(e) => select(e.target.files?.[0])} />
      {error && <div role="alert" className="flex items-start gap-2 rounded-md border border-destructive/35 bg-destructive/10 px-4 py-3 text-sm text-destructive"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0"/><span>{error}</span></div>}
      {success && <div role="status" className="flex items-center gap-2 rounded-md border border-emerald-500/30 bg-emerald-500/[0.06] px-4 py-3 text-sm text-foreground"><CheckCircle2 className="h-4 w-4 text-emerald-600"/><span>“{success.original_filename}” uploaded and processed successfully.</span></div>}
      {busy ? <div role="status" aria-live="polite" className="flex items-center gap-3 rounded-lg border border-primary/30 bg-primary/[0.04] p-5"><Loader2 className="h-5 w-5 animate-spin text-primary"/><div><p className="text-sm font-medium">Uploading and processing document…</p><p className="text-xs text-muted-foreground">Ingestion runs until the server responds.</p></div></div> : file ? <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/25 p-4"><div className="flex min-w-0 items-center gap-3"><FileText className="h-5 w-5 shrink-0 text-primary"/><div className="min-w-0"><p className="truncate text-sm font-medium">{file.name}</p><p className="text-xs text-muted-foreground">{formatFileSize(file.size)}</p></div></div><div className="flex gap-2"><Button type="button" variant="ghost" size="sm" onClick={() => {setFile(null);setError("");}}> <X className="h-3.5 w-3.5"/>Remove</Button><Button type="button" size="sm" onClick={upload}>Upload PDF</Button></div></div> : <div onDragOver={(e)=>e.preventDefault()} onDrop={(e)=>{e.preventDefault();select(e.dataTransfer.files[0]);}} className={cn("flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-border bg-muted/25 px-4 py-8 text-center transition-colors hover:border-primary/45")}><div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary"><Upload className="h-5 w-5"/></div><p className="text-sm font-medium">Drag and drop your PDF here</p><p className="mt-1 text-xs text-muted-foreground">Single PDF, up to 20 MiB</p><Button className="mt-4" type="button" variant="outline" size="sm" onClick={()=>inputRef.current?.click()}>Browse Files</Button></div>}
    </CardContent>
  </Card>;
}
