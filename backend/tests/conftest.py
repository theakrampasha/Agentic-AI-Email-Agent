"""
Pytest fixtures using an isolated SQLite database, authenticated JWT client,
and seeded mock workspace.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.migrations import ensure_default_user_and_account
from app.core.security import create_access_token
from app.main import create_app
from app.services.email_service import MockGmailService


@pytest.fixture()
def db_session():
    """Create a fresh in-memory SQLite database for each test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    user, account = ensure_default_user_and_account(session)
    synced = MockGmailService().sync_emails(session, max_results=20)
    for em in synced:
        em.user_id = user.id
        em.account_id = account.id
    session.commit()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    """Authenticated FastAPI TestClient wired to the isolated test database."""
    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    user, _ = ensure_default_user_and_account(db_session)
    token = create_access_token(user.id, user.email)

    with TestClient(app) as test_client:
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client


@pytest.fixture()
def unauth_client(db_session):
    """Unauthenticated FastAPI TestClient for testing 401 protection."""
    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
