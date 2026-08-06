"""Shared test fixtures for integration tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401 — registers all mappers with Base
from app.core.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    """TestClient backed by an in-memory SQLite database.

    Startup events are intentionally NOT triggered (no context-manager usage)
    so the PostgreSQL-specific ALTER TABLE in _startup_db is never executed.
    Tables are created directly from the ORM metadata.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Do NOT use `with TestClient(app)` — that triggers startup/shutdown events
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
