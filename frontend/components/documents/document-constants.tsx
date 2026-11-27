import { Badge } from "@/components/ui/badge";
import { formatFileSize } from "@/lib/utils";
import type { DocumentLibraryItem, DocumentProcessingStatus } from "@/types";

export const MAX_PDF_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20 MiB

export function validatePdfFile(file: File): string | null {
  const isPdfExtension = file.name.toLowerCase().endsWith(".pdf");
  const isPdfMime = file.type === "application/pdf";
  const hasKnownNonPdfMime = file.type !== "" && !isPdfMime;

  if (hasKnownNonPdfMime || (!isPdfMime && !isPdfExtension)) {
    return `"${file.name}" is not a supported PDF file. Please select a .pdf document.`;
  }

  if (file.size === 0) {
    return `"${file.name}" is empty (0 B). Please select a valid PDF document.`;
  }

  if (file.size > MAX_PDF_FILE_SIZE_BYTES) {
    return `"${file.name}" (${formatFileSize(file.size)}) exceeds the 20 MB maximum file size.`;
  }

  return null;
}

export function DocumentStatusBadge({ status }: { status: DocumentProcessingStatus }) {
  if (status === "ready") {
    return <Badge variant="success">Ready</Badge>;
  }
  if (status === "processing") {
    return <Badge variant="warning">Processing</Badge>;
  }
  return <Badge variant="destructive">Failed</Badge>;
}

/**
 * Clearly labelled sample records for Phase 10.4 UI preview only.
 * Backend integration (GET /api/documents) is scheduled for Phase 10.7.
 */
export const SAMPLE_DOCUMENTS: DocumentLibraryItem[] = [
  {
    key: "sample-1",
    title: "Attention Is All You Need",
    originalFilename: "vaswani-2017-attention.pdf",
    documentType: "PDF",
    fileSize: 2_215_424,
    uploadedAt: "3 days ago",
    status: "ready",
    chunkCount: 48,
    isSample: true,
  },
  {
    key: "sample-2",
    title: "REALM: Retrieval-Augmented Language Model Pre-Training",
    originalFilename: "guu-2020-realm.pdf",
    documentType: "PDF",
    fileSize: 3_481_600,
    uploadedAt: "3 days ago",
    status: "ready",
    chunkCount: 71,
    isSample: true,
  },
  {
    key: "sample-3",
    title: "Dense Passage Retrieval for Open-Domain Question Answering",
    originalFilename: "karpukhin-2020-dpr.pdf",
    documentType: "PDF",
    fileSize: 1_843_200,
    uploadedAt: "1 hour ago",
    status: "processing",
    chunkCount: null,
    isSample: true,
  },
  {
    key: "sample-4",
    title: "Scanned Appendix (Unreadable Text Layer)",
    originalFilename: "appendix-scan-sample.pdf",
    documentType: "PDF",
    fileSize: 8_912_896,
    uploadedAt: "2 days ago",
    status: "failed",
    chunkCount: null,
    isSample: true,
  },
];
