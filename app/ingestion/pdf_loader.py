from pathlib import Path
import pymupdf


def load_pdf(
    pdf_path: str | Path,
    document_id: str | None = None,
    source: str | None = None,
) -> list[dict]:
    """
    Load a PDF and extract text page by page.
    Preserve page numbers and document metadata.
    """

    pdf_path = Path(pdf_path)

    # Check whether the PDF exists
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    pages = []

    # Open the PDF
    document = pymupdf.open(str(pdf_path))

    try:
        # Extract document-level metadata
        document_metadata = document.metadata or {}

        # Visit every page
        for page_index, page in enumerate(document):

            # Extract text from the current page
            text = page.get_text("text").strip()

            # Store the extracted information
            page_data = {
                "source": source or pdf_path.name,
                "page_number": page_index + 1,
                "text": text,
                "metadata": {
                    "title": document_metadata.get("title"),
                    "author": document_metadata.get("author"),
                    "subject": document_metadata.get("subject"),
                }
            }
            if document_id:
                page_data["document_id"] = document_id

            pages.append(page_data)

    finally:
        # Always close the PDF
        document.close()

    return pages
