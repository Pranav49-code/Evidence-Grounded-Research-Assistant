def chunk_pages(
    pages: list[dict],
    chunk_size: int = 250,
    overlap: int = 50
) -> list[dict]:
    """
    Split extracted PDF pages into smaller overlapping chunks.
    Preserve document source, page number and metadata.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size")

    all_chunks = []

    for page in pages:

        words = page["text"].split()

        start = 0
        chunk_index = 0

        while start < len(words):

            end = start + chunk_size

            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            chunk = {
                "chunk_id": (
                    f"{page['source']}_"
                    f"p{page['page_number']}_"
                    f"c{chunk_index}"
                ),
                "source": page["source"],
                "page_number": page["page_number"],
                "chunk_index": chunk_index,
                "text": chunk_text,
                "metadata": page["metadata"]
            }

            all_chunks.append(chunk)

            chunk_index += 1

            # Move forward while retaining the overlap
            start += chunk_size - overlap

    return all_chunks
