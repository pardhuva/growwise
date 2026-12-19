from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from tests import database_guard

# Importing the app makes its database connection, so this has to come first.
try:
    database_guard.protect()
except database_guard.UnsafeTestDatabase as problem:
    pytest.exit(f"No test was run. {problem}", returncode=4)

import app.models  # noqa: E402, F401 - ensure all ORM models are registered on Base.metadata
from app.core import rate_limit  # noqa: E402
from app.core.config import app_settings  # noqa: E402
from app.db.session import Base, get_db, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.services.agents import retrieval  # noqa: E402
from app.services.agents.references import load_chunks  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide a fresh isolated in-memory SQLite database session per test."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    if test_engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless asked; PostgreSQL always enforces them.
        @event.listens_for(test_engine, "connect")
        def enforce_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture(autouse=True)
def suggestions_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start from the default, whatever the developer's own .env says."""
    monkeypatch.setattr(app_settings, "REQUIREMENT_SUGGESTIONS", "off")


@pytest.fixture(autouse=True)
def fresh_rate_limits() -> None:
    """Every test starts with no counted attempts."""
    for limiter in (
        rate_limit.login_attempts,
        rate_limit.login_failures,
        rate_limit.account_login_failures,
        rate_limit.known_client_login_failures,
        rate_limit.registrations,
        rate_limit.suggestion_runs,
        rate_limit.agent_runs,
        rate_limit.agent_steps,
    ):
        limiter.clear()


@pytest.fixture()
def client(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test DB and test JWT key."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-not-for-production")

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # Background work opens its own session on the same test database.
    open_session = sessionmaker(bind=db_session.get_bind(), autoflush=False)
    app.dependency_overrides[get_session_factory] = lambda: open_session
    # So does the clean-up at startup, which would otherwise use the real one.
    monkeypatch.setattr("app.main.SessionLocal", open_session)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def no_embedding_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Search the reference notes by words, so that no test needs a running Ollama."""
    monkeypatch.setattr(retrieval, "_shared", retrieval.Retriever(load_chunks()))
