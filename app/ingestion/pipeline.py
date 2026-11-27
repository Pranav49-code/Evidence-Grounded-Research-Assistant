from pathlib import Path

from app.ingestion.pdf_loader import load_pdf
from app.ingestion.text_cleaner import clean_text
from app.ingestion.chunker import chunk_pages


def ingest_pdf(
    pdf_path: str | Path,
    document_id: str | None = None,
    original_filename: str | None = None,
) -> list[dict]:
    """
    Complete PDF ingestion pipeline:
    Load PDF -> Clean text -> Create chunks.
    """

    # Step 1: Extract pages from PDF
    pages = load_pdf(pdf_path, document_id=document_id, source=original_filename)

    # Step 2: Clean extracted text
    for page in pages:
        page["text"] = clean_text(page["text"])

    # Step 3: Create chunks
    chunks = chunk_pages(pages, document_id=document_id)

    return chunks
