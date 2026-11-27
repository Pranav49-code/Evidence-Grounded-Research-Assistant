"""Helpers for logging provider errors without leaking credentials."""
import re


_SECRET_PATTERNS = (
    (re.compile(r"(?i)(api[_ -]?key|authorization|password|passwd|token|secret)(\s*[:=]\s*)(?:bearer\s+)?([^\s,;]+)"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer [REDACTED]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{20,})\b"), "[REDACTED_KEY]"),
)


def sanitize_log_text(value: object) -> str:
    text = str(value)
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text[:2000]
