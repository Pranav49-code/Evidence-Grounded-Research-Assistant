
import re


def split_sentences(text: str) -> list[str]:
    """
    Split text into sentences while preserving sentence content.
    """
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 250,
    overlap: int = 50,
    document_id: str | None = None
) -> list[dict]:
    """
    Create sentence-aware overlapping chunks from PDF pages.

    Preserves source, page number and metadata. Optionally attaches document_id.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size")

    all_chunks = []

    for page in pages:

        sentences = split_sentences(page["text"])

        current_sentences = []
        current_word_count = 0
        chunk_index = 0

        for sentence in sentences:

            sentence_word_count = len(sentence.split())

            if (
                current_sentences
                and current_word_count + sentence_word_count > chunk_size
            ):

                chunk_text = " ".join(current_sentences)

                chunk_dict = {
                    "chunk_id": (
                        f"{document_id}_" if document_id else ""
                    ) + (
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
                if document_id:
                    chunk_dict["document_id"] = document_id

                all_chunks.append(chunk_dict)

                chunk_index += 1

                # Retain approximately the requested overlap.
                overlap_sentences = []
                overlap_words = 0

                for previous_sentence in reversed(current_sentences):

                    word_count = len(previous_sentence.split())

                    if overlap_words + word_count > overlap:
                        break

                    overlap_sentences.insert(0, previous_sentence)
                    overlap_words += word_count

                current_sentences = overlap_sentences
                current_word_count = overlap_words

            current_sentences.append(sentence)
            current_word_count += sentence_word_count

        # Save the final chunk on the page.
        if current_sentences:

            chunk_text = " ".join(current_sentences)

            chunk_dict = {
                "chunk_id": (
                    f"{document_id}_" if document_id else ""
                ) + (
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
            if document_id:
                chunk_dict["document_id"] = document_id

            all_chunks.append(chunk_dict)

    return all_chunks
