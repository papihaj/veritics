"""
Integration tests: full API → service → DB flow.

These tests exercise multiple layers together (HTTP, endpoints, services, DB).
External services (S3, Pinecone, Supabase auth) remain mocked via conftest.

Run only integration tests:
    pytest tests/ -m integration -v

Run all tests except integration (faster):
    pytest tests/ -m "not integration" -v
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app


@pytest.fixture
def client():
    """Test client for integration tests (uses conftest overrides: test DB, mocks)."""
    return TestClient(app)


@pytest.mark.integration
def test_full_project_lifecycle(client, auth_headers, use_auth_override):
    """Create project → list → get with files → update → delete (full flow)."""
    # Create
    create_resp = client.post(
        "/projects",
        json={"name": "Integration Project", "description": "End-to-end test"},
        headers=auth_headers,
    )
    assert create_resp.status_code == 200
    data = create_resp.json()
    project_id = data["id"]
    assert data["name"] == "Integration Project"

    # List (should include the new project)
    list_resp = client.get("/projects", headers=auth_headers)
    assert list_resp.status_code == 200
    projects = list_resp.json()["projects"]
    ids = [p["id"] for p in projects]
    assert project_id in ids

    # Get single project with files
    get_resp = client.get(f"/projects/{project_id}", headers=auth_headers)
    assert get_resp.status_code == 200
    project = get_resp.json()["project"]
    assert project["id"] == project_id
    assert project["files"] == []

    # Update
    update_resp = client.patch(
        f"/projects/{project_id}",
        json={"name": "Updated Name", "description": "Updated desc"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "Updated Name"

    # Delete
    delete_resp = client.delete(f"/projects/{project_id}", headers=auth_headers)
    assert delete_resp.status_code == 200

    # Verify gone
    get_after = client.get(f"/projects/{project_id}", headers=auth_headers)
    assert get_after.status_code == 404


@pytest.mark.integration
def test_project_file_upload_and_status_flow(client, auth_headers, use_auth_override):
    """Create project → upload file → get status → delete file (full flow)."""
    # Create project
    create_resp = client.post(
        "/projects",
        json={"name": "File Flow Project"},
        headers=auth_headers,
    )
    assert create_resp.status_code == 200
    project_id = create_resp.json()["id"]

    # Upload file
    upload_resp = client.post(
        f"/projects/{project_id}/files",
        files={"file": ("report.pdf", b"fake pdf bytes", "application/pdf")},
        headers=auth_headers,
    )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    file_id = upload_data["id"]
    assert upload_data["status"] == "pending"

    # Get file status
    status_resp = client.get(
        f"/projects/{project_id}/files/{file_id}/status",
        headers=auth_headers,
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["filename"] == "report.pdf"

    # Delete file
    delete_resp = client.delete(
        f"/projects/{project_id}/files/{file_id}",
        headers=auth_headers,
    )
    assert delete_resp.status_code == 200

    # Status should 404
    status_after = client.get(
        f"/projects/{project_id}/files/{file_id}/status",
        headers=auth_headers,
    )
    assert status_after.status_code == 404
