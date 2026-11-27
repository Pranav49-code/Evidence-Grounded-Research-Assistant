"""Process-local, opt-in Gemini timeout injection for controlled local tests."""
import os
import threading


_lock = threading.Lock()
_remaining = 3
_ACTIVATION_FLAG = "RESEARCHAI_INJECT_GEMINI_TIMEOUTS"
_MODE_FLAG = "RESEARCHAI_ENV"


def maybe_raise_gemini_timeout() -> None:
    """Inject at most three retryable timeouts when explicitly enabled locally."""
    global _remaining
    if os.getenv(_ACTIVATION_FLAG) != "1":
        return

    mode = os.getenv(_MODE_FLAG, "production").strip().lower()
    if mode not in {"local", "development", "test"}:
        raise RuntimeError("Local Gemini failure injection refused outside local/test mode.")

    with _lock:
        if _remaining <= 0:
            return
        _remaining -= 1
    raise TimeoutError("Injected local Gemini timeout for fallback verification.")


def _reset_for_tests() -> None:
    global _remaining
    with _lock:
        _remaining = 3
