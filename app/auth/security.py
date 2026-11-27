import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, status

from app.core.config import FRONTEND_ORIGIN

_password_hasher = PasswordHasher()


def normalize_email(email: str) -> str:
    """Normalize an email address for consistent lookup and uniqueness."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    """Generate a cryptographically secure random session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Return the SHA-256 hex digest of a raw session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def validate_origin(request: Request) -> None:
    """Validate the request Origin header against the configured frontend origin."""
    origin = request.headers.get("origin")
    if not origin or origin.rstrip("/").lower() != FRONTEND_ORIGIN.rstrip("/").lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing request origin.",
        )


def validate_origin_if_present(request: Request) -> None:
    """Validate the Origin header when provided (e.g. browser cross-origin POSTs)."""
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/").lower() != FRONTEND_ORIGIN.rstrip("/").lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid request origin.",
        )
