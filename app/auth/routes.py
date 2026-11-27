import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import (
    get_current_session,
    get_current_user,
    require_csrf_origin,
)
from app.auth.schemas import (
    AuthMessageResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)
from app.auth.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    normalize_email,
    validate_origin_if_present,
    verify_password,
)
from app.core.config import (
    AUTH_DB_PATH,
    SESSION_COOKIE_NAME,
    SESSION_COOKIE_SAMESITE,
    SESSION_COOKIE_SECURE,
    SESSION_LIFETIME_SECONDS,
)
from app.db.database import get_db
from app.db.models import User, UserSession

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])

MAX_PROFILE_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB
_MEDIA_TYPE_BY_EXT = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _get_profile_photos_dir() -> Path:
    return Path(AUTH_DB_PATH).resolve().parent / "profile_photos"


def _detect_image_extension(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _resolve_photo_path(filename: str | None) -> Path | None:
    if not filename or "/" in filename or "\\" in filename:
        return None
    photos_dir = _get_profile_photos_dir().resolve()
    candidate = (photos_dir / filename).resolve()
    if candidate.parent != photos_dir or candidate.name != filename:
        return None
    return candidate


def _delete_photo_file(filename: str | None) -> None:
    path = _resolve_photo_path(filename)
    if path is not None:
        path.unlink(missing_ok=True)


def _to_user_response(user: User) -> UserResponse:
    photo_url = (
        f"/api/auth/me/photo?v={user.profile_photo_filename}"
        if user.profile_photo_filename
        else None
    )
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        age=user.age,
        pronouns=user.pronouns,
        institute=user.institute,
        position=user.position,
        profile_photo_url=photo_url,
        created_at=user.created_at,
    )


@auth_router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(validate_origin_if_present)],
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    existing = db.query(User).filter(User.email == email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    return _to_user_response(user)


@auth_router.post(
    "/login",
    response_model=UserResponse,
    dependencies=[Depends(validate_origin_if_present)],
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    email = normalize_email(payload.email)
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(user.password_hash, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    raw_token = generate_session_token()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=SESSION_LIFETIME_SECONDS)

    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        created_at=now,
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite=SESSION_COOKIE_SAMESITE,
        max_age=SESSION_LIFETIME_SECONDS,
        path="/",
    )
    return _to_user_response(user)


@auth_router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return _to_user_response(current_user)


@auth_router.patch(
    "/me",
    response_model=UserResponse,
    dependencies=[Depends(require_csrf_origin)],
)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.name = payload.name
    current_user.age = payload.age
    current_user.pronouns = payload.pronouns
    current_user.institute = payload.institute
    current_user.position = payload.position
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return _to_user_response(current_user)


@auth_router.post(
    "/me/photo",
    response_model=UserResponse,
    dependencies=[Depends(require_csrf_origin)],
)
async def upload_profile_photo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        data = await file.read(MAX_PROFILE_PHOTO_BYTES + 1)
    finally:
        await file.close()

    if len(data) > MAX_PROFILE_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Profile photo must be 5 MB or smaller.",
        )

    ext = _detect_image_extension(data)
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload a JPEG, PNG, or WebP image.",
        )

    photos_dir = _get_profile_photos_dir()
    photos_dir.mkdir(parents=True, exist_ok=True)
    new_filename = f"{current_user.id}_{uuid.uuid4().hex}{ext}"
    target_path = photos_dir / new_filename
    target_path.write_bytes(data)

    old_filename = current_user.profile_photo_filename
    current_user.profile_photo_filename = new_filename
    db.add(current_user)
    db.commit()
    db.refresh(current_user)

    if old_filename and old_filename != new_filename:
        _delete_photo_file(old_filename)

    return _to_user_response(current_user)


@auth_router.get("/me/photo")
def get_profile_photo(current_user: User = Depends(get_current_user)):
    path = _resolve_photo_path(current_user.profile_photo_filename)
    if path is None or not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile photo not found.",
        )
    media_type = _MEDIA_TYPE_BY_EXT.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type)


@auth_router.delete(
    "/me/photo",
    response_model=UserResponse,
    dependencies=[Depends(require_csrf_origin)],
)
def delete_profile_photo(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old_filename = current_user.profile_photo_filename
    current_user.profile_photo_filename = None
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    _delete_photo_file(old_filename)
    return _to_user_response(current_user)


@auth_router.post(
    "/logout",
    response_model=AuthMessageResponse,
    dependencies=[Depends(require_csrf_origin)],
)
def logout(
    response: Response,
    auth: tuple[User, UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    _, session = auth
    session.revoked_at = datetime.now(timezone.utc)
    db.add(session)
    db.commit()

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite=SESSION_COOKIE_SAMESITE,
    )
    return AuthMessageResponse(message="Logged out successfully.")
