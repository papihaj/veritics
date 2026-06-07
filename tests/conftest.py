"""Pytest configuration and fixtures."""

import os
import sys
from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_db
from app.api.main import app
from app.core.security import get_current_user
from app.db.schema import Base


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: mark test as integration (full API + DB flow, external services mocked).",
    )


def _create_test_db():
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


TestSessionLocal = _create_test_db()


def _get_test_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


class MockUser:
    id = "test-user-123"
    email = "test@example.com"


def _get_mock_current_user():
    return MockUser()


app.dependency_overrides[get_db] = _get_test_db


@pytest.fixture
def use_auth_override():
    """Apply mock auth for tests that hit protected endpoints."""
    app.dependency_overrides[get_current_user] = _get_mock_current_user
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture(autouse=True)
def _patch_external_services():
    """Patch local storage and ChromaDB to avoid side effects in tests."""
    mock_chroma = MagicMock()
    mock_chroma.delete_chunks = MagicMock()
    mock_chroma.delete_namespace = MagicMock()

    with (
        patch("app.api.endpoints.projects.s3_upload", MagicMock()),
        patch("app.services.s3_service.upload_file", MagicMock()),
        patch("app.services.s3_service.delete_file", MagicMock()),
        patch("app.services.s3_service.get_object_stream") as mock_stream,
        patch("app.services.project_service.s3_delete", MagicMock()),
        patch("app.services.project_service.get_chroma_client", return_value=mock_chroma),
        patch("app.extraction.pipeline.process_document_async", MagicMock()),
        patch("app.extraction.pipeline.process_insights_async", MagicMock()),
    ):
        mock_stream.return_value = (BytesIO(b"fake pdf content"), "application/pdf", 17)
        yield


@pytest.fixture
def auth_headers():
    return {"Authorization": "Bearer test-token"}


@pytest.fixture
def client():
    return TestClient(app)
