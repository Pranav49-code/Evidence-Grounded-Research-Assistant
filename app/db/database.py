from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from fastapi import HTTPException
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import AUTH_DB_PATH, DATABASE_URL

Base = declarative_base()


def _normalize_database_url(database_url: str) -> str:
    """Normalize common PostgreSQL URLs to the configured psycopg 3 driver."""
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg2://"):
        if database_url.startswith(prefix):
            return "postgresql+psycopg://" + database_url[len(prefix):]
    return database_url


def _build_engine(database_url: str | None = DATABASE_URL, db_path: str = AUTH_DB_PATH):
    if database_url:
        return create_engine(
            _normalize_database_url(database_url),
            connect_args={"connect_timeout": 5},
        )

    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
database_available = True


def init_db() -> None:
    """Initialize tables when the configured database is reachable.

    A remote database outage should not prevent the API process from starting;
    database-backed requests will report the unavailable dependency instead.
    """
    global database_available
    import app.db.models  # noqa: F401

    try:
        Base.metadata.create_all(bind=engine)
        if engine.dialect.name == "sqlite":
            _ensure_user_profile_columns()
        database_available = True
    except OperationalError:
        database_available = False


def _ensure_user_profile_columns() -> None:
    """Add new optional profile columns to existing SQLite users table if missing."""
    expected_columns = {
        "age": "INTEGER",
        "pronouns": "VARCHAR(64)",
        "institute": "VARCHAR(200)",
        "position": "VARCHAR(120)",
        "profile_photo_filename": "VARCHAR(255)",
    }
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(users)")).fetchall()
        existing = {row[1] for row in rows}
        for col_name, col_type in expected_columns.items():
            if col_name not in existing:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}"))


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session and close it after use."""
    db = SessionLocal()
    try:
        yield db
    except OperationalError as error:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="The account database is temporarily unavailable. Please try again shortly.",
        ) from error
    finally:
        db.close()
