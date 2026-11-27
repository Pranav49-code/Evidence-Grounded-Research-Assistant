from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.security import hash_session_token, validate_origin
from app.core.config import SESSION_COOKIE_NAME
from app.db.database import get_db
from app.db.models import User, UserSession


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    """Validate the session cookie and return the (User, UserSession) pair."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )

    token_hash = hash_session_token(raw_token)
    session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_hash)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session.",
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked.",
        )

    if _ensure_utc(session.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired.",
        )

    user = db.query(User).filter(User.id == session.user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session.",
        )

    return user, session


def get_current_user(
    auth: tuple[User, UserSession] = Depends(get_current_session),
) -> User:
    """Reusable FastAPI dependency returning the authenticated User."""
    return auth[0]


def require_csrf_origin(request: Request) -> None:
    """Enforce Origin validation for state-changing cookie-authenticated requests."""
    validate_origin(request)
