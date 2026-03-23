"""Pytest configuration and fixtures.

Integration tests: use @pytest.mark.integration and exercise full API → service → DB flows.
Run with: pytest tests/ -m integration
Skip them: pytest tests/ -m "not integration"
"""

import os


def pytest_configure(config):
    """Register custom markers (e.g. integration)."""
    config.addinivalue_line(
        "markers",
        "integration: mark test as integration (full API + DB flow, external services mocked).",
    )


import os
import sys
from unittest.mock import MagicMock, patch

# Set mock env vars before any imports
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "test-key"
os.environ["AWS_ACCESS_KEY_ID"] = "test-key"
os.environ["AWS_SECRET_ACCESS_KEY"] = "test-secret"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_BUCKET_NAME"] = "test-bucket"
os.environ["HUGGINGFACE_API_TOKEN"] = "test-token"
os.environ["PINECONE_API_KEY"] = "test-pinecone-key"

# Mock external modules before they're imported
sys.modules["supabase"] = MagicMock()

import pytest

# In-memory test database
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fastapi.testclient import TestClient

from app.db.schema import Base
from app.api.deps import get_db
from app.api.main import app
from app.core.security import get_current_user


def _create_test_db():
    """Create SQLite test database (file-based for connection consistency)."""
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    # Use a module-level path so the same DB is used for all sessions
    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


TestSessionLocal = _create_test_db()


def _get_test_db():
    """Yield a test database session. Each request gets a fresh session."""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Mock user for authenticated requests
class MockUser:
    id = "test-user-123"
    email = "test@example.com"


def _get_mock_current_user():
    """Return mock user for tests."""
    return MockUser()


# Apply get_db override always (in-memory test DB)
app.dependency_overrides[get_db] = _get_test_db

# get_current_user override: applied only when use_auth_override fixture is used
# Tests that need to verify 401 (e.g. test_projects_endpoint_requires_auth) should NOT use that fixture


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
    """Patch S3 and Pinecone to avoid external calls in tests."""
    mock_pinecone = MagicMock()
    mock_pinecone.delete_chunks = MagicMock()
    mock_pinecone.delete_namespace = MagicMock()

    with (
        patch("app.api.endpoints.projects.s3_upload", MagicMock()),
        patch("app.services.s3_service.upload_file", MagicMock()),
        patch("app.services.s3_service.delete_file", MagicMock()),
        patch("app.services.s3_service.generate_signed_url", return_value="https://signed.example.com/doc.pdf"),
        patch("app.services.s3_service.get_object_stream") as mock_stream,
        patch("app.services.project_service.s3_delete", MagicMock()),
        patch("app.services.project_service.get_pinecone_client", return_value=mock_pinecone),
        patch("app.extraction.pipeline.process_document_async", MagicMock()),
        patch("app.extraction.pipeline.process_insights_async", MagicMock()),
    ):
        # get_object_stream returns (body, content_type, content_length); body must be readable
        from io import BytesIO
        mock_stream.return_value = (BytesIO(b"fake pdf content"), "application/pdf", 17)
        yield


@pytest.fixture
def auth_headers():
    """Headers with Bearer token for authenticated requests."""
    return {"Authorization": "Bearer test-token"}


@pytest.fixture
def client():
    """Create test client (shared across all test modules)."""
    return TestClient(app)
