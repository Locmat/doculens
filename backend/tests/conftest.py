"""Pytest fixtures wired to real PostgreSQL 16 + pgvector."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import DEFAULT_CORPUS_PATH, Settings, get_settings
from app.db import Base, init_db
from app.main import app, get_db


@pytest.fixture(scope="session")
def pg_engine():
    db_url = (
        os.getenv("TEST_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or "postgresql+psycopg://doculens:doculens@localhost:5432/doculens_test"
    )
    engine = create_engine(db_url, pool_pre_ping=True)
    init_db(engine)
    Base.metadata.drop_all(bind=engine)
    init_db(engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(pg_engine) -> Generator[Session, None, None]:
    TestingSession = sessionmaker(
        bind=pg_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSession()
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(
    pg_engine,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    monkeypatch.setattr("app.main.engine", pg_engine)
    monkeypatch.setattr(
        "app.main.SessionLocal",
        sessionmaker(bind=pg_engine, autoflush=False, autocommit=False, expire_on_commit=False),
    )
    monkeypatch.setenv("DOCULENS_AUTO_SEED", "false")
    get_settings.cache_clear()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    def override_settings() -> Settings:
        return Settings(
            corpus_path=str(DEFAULT_CORPUS_PATH),
            auto_seed=False,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()
