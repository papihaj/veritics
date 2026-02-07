"""Basic API tests."""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


def test_health_endpoint(client):
    """Test that health endpoint returns ok status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_endpoint(client):
    """Test that root endpoint returns running message."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "API is running"}


def test_projects_endpoint_requires_auth(client):
    """Test that projects endpoint requires authentication."""
    response = client.get("/projects")
    # Should return 401 Unauthorized without auth token
    assert response.status_code == 401
