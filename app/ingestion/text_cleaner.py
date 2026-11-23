import re


def clean_text(text: str) -> str:
    """
    Clean extracted PDF text while preserving paragraph boundaries.
    """

    # Replace unusual spaces with normal spaces
    text = text.replace("\u00a0", " ")

    # Remove soft hyphens
    text = text.replace("\u00ad", "")

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Join words split by hyphenation across lines
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)

    # Replace single line breaks with spaces
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)

    # Remove repeated spaces and tabs
    text = re.sub(r"[ \t]+", " ", text)

    # Normalize excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
