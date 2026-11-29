from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, engine

import app.db.database as database


def test_default_engine_uses_existing_sqlite_path(tmp_path):
    db_path = tmp_path / "existing" / "auth.db"
    engine = database._build_engine(database_url=None, db_path=str(db_path))
    try:
        assert engine.dialect.name == "sqlite"
        assert engine.url.database == str(db_path)
        assert engine.url.database.endswith("auth.db")
        assert engine.dialect.create_connect_args(engine.url)[1]["check_same_thread"] is False
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "database_url",
    [
        "postgres://user:password@example.supabase.co:5432/postgres",
        "postgresql://user:password@example.supabase.co:5432/postgres",
        "postgresql+psycopg2://user:password@example.supabase.co:5432/postgres",
    ],
)
def test_postgresql_database_url_selects_postgresql_engine(database_url):
    normalized = database._normalize_database_url(database_url)
    parsed = engine.make_url(normalized)

    assert parsed.drivername == "postgresql+psycopg"
    assert parsed.get_backend_name() == "postgresql"


def test_postgresql_initialization_skips_sqlite_migration(monkeypatch):
    engine = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database.Base.metadata, "create_all", lambda bind: None)
    monkeypatch.setattr(database, "_ensure_user_profile_columns", lambda: pytest.fail("SQLite migration ran for PostgreSQL"))

    database.init_db()


def test_sqlite_initialization_creates_tables_and_runs_migration(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'initialize.db'}",
        connect_args={"check_same_thread": False},
    )
    migrated = []
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "_ensure_user_profile_columns", lambda: migrated.append(True))

    database.init_db()

    assert "users" in database.Base.metadata.tables
    assert "conversations" in database.Base.metadata.tables
    assert migrated == [True]
    engine.dispose()
