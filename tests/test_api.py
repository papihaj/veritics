"""Basic API tests."""

import pytest
from fastapi.testclient import TestClient


def test_health_endpoint():
    """Test that health endpoint returns ok status."""
    # Import here to avoid issues with missing env vars during collection
    from app.api.main import app

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_endpoint():
    """Test that root endpoint returns running message."""
    from app.api.main import app

    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "API is running"}


def test_projects_endpoint_requires_auth():
    """Test that projects endpoint requires authentication."""
    from app.api.main import app

    client = TestClient(app)
    response = client.get("/projects")

    # Should return 403 Forbidden without auth token
    assert response.status_code == 403
