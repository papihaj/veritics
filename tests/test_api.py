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
    # No auth override: real get_current_user runs, no token => 401
    response = client.get("/projects")
    # Should return 401 Unauthorized without auth token
    assert response.status_code == 401


# ── Project CRUD (authenticated) ───────────────────────────────────────────


def test_create_project_returns_project(client, auth_headers, use_auth_override):
    """Create project returns project with id, name, description."""
    response = client.post(
        "/projects",
        json={"name": "My Project", "description": "Test diligence"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["name"] == "My Project"
    assert data["description"] == "Test diligence"
    assert data["status"] == "active"
    assert "created_at" in data


def test_create_project_accepts_minimal_payload(client, auth_headers, use_auth_override):
    """Create project accepts name only."""
    response = client.post(
        "/projects",
        json={"name": "Minimal"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Minimal"


def test_get_projects_returns_list(client, auth_headers, use_auth_override):
    """Get projects returns projects array."""
    response = client.get("/projects", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "projects" in data
    assert isinstance(data["projects"], list)


def test_get_projects_includes_file_count(client, auth_headers, use_auth_override):
    """Get projects includes file_count for each project."""
    client.post("/projects", json={"name": "P1", "description": None}, headers=auth_headers)
    response = client.get("/projects", headers=auth_headers)
    assert response.status_code == 200
    projects = response.json()["projects"]
    assert len(projects) >= 1
    assert "file_count" in projects[0]


def test_get_project_returns_404_for_nonexistent(client, auth_headers, use_auth_override):
    """Get single project returns 404 when project does not exist."""
    response = client.get("/projects/99999", headers=auth_headers)
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_project_returns_project_with_files(client, auth_headers, use_auth_override):
    """Get single project returns project with files array."""
    create_resp = client.post("/projects", json={"name": "P1", "description": None}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.get(f"/projects/{project_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "project" in data
    assert data["project"]["id"] == project_id
    assert data["project"]["name"] == "P1"
    assert "files" in data["project"]
    assert isinstance(data["project"]["files"], list)


def test_update_project_returns_404_for_nonexistent(client, auth_headers, use_auth_override):
    """Update project returns 404 when project does not exist."""
    response = client.patch(
        "/projects/99999",
        json={"name": "Updated"},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_update_project_updates_fields(client, auth_headers, use_auth_override):
    """Update project modifies name and description."""
    create_resp = client.post("/projects", json={"name": "Original", "description": "Old"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.patch(
        f"/projects/{project_id}",
        json={"name": "Updated Name", "description": "New desc"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["description"] == "New desc"


def test_delete_project_returns_404_for_nonexistent(client, auth_headers, use_auth_override):
    """Delete project returns 404 when project does not exist."""
    response = client.delete("/projects/99999", headers=auth_headers)
    assert response.status_code == 404


def test_delete_project_removes_project(client, auth_headers, use_auth_override):
    """Delete project removes the project."""
    create_resp = client.post("/projects", json={"name": "To Delete", "description": None}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.delete(f"/projects/{project_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "Project deleted successfully"
    get_resp = client.get(f"/projects/{project_id}", headers=auth_headers)
    assert get_resp.status_code == 404


# ── Project file management ─────────────────────────────────────────────────


def test_upload_project_file_returns_pending_status(client, auth_headers, use_auth_override):
    """Upload file returns id, status pending, and message."""
    create_resp = client.post("/projects", json={"name": "P1"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.post(
        f"/projects/{project_id}/files",
        files={"file": ("document.pdf", b"fake pdf content", "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["status"] == "pending"
    assert "File uploaded" in data["message"]


def test_upload_project_file_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Upload file returns 404 when project does not exist."""
    response = client.post(
        "/projects/99999/files",
        files={"file": ("doc.pdf", b"content", "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_get_file_status_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Get file status returns 404 when project does not exist."""
    response = client.get("/projects/99999/files/1/status", headers=auth_headers)
    assert response.status_code == 404


def test_get_file_status_returns_404_for_nonexistent_file(client, auth_headers, use_auth_override):
    """Get file status returns 404 when file does not exist."""
    create_resp = client.post("/projects", json={"name": "P1"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.get(f"/projects/{project_id}/files/99999/status", headers=auth_headers)
    assert response.status_code == 404


def test_get_file_status_returns_status_after_upload(client, auth_headers, use_auth_override):
    """Get file status returns filename and status after upload."""
    create_resp = client.post("/projects", json={"name": "P1"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    upload_resp = client.post(
        f"/projects/{project_id}/files",
        files={"file": ("report.pdf", b"content", "application/pdf")},
        headers=auth_headers,
    )
    file_id = upload_resp.json()["id"]
    response = client.get(f"/projects/{project_id}/files/{file_id}/status", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "report.pdf"
    assert data["status"] in ("pending", "processing")


def test_delete_project_file_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Delete file returns 404 when project does not exist."""
    response = client.delete("/projects/99999/files/1", headers=auth_headers)
    assert response.status_code == 404


def test_delete_project_file_removes_file(client, auth_headers, use_auth_override):
    """Delete file removes the file and returns success."""
    create_resp = client.post("/projects", json={"name": "P1"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    upload_resp = client.post(
        f"/projects/{project_id}/files",
        files={"file": ("to_delete.pdf", b"x", "application/pdf")},
        headers=auth_headers,
    )
    file_id = upload_resp.json()["id"]
    response = client.delete(f"/projects/{project_id}/files/{file_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "File deleted successfully"
    status_resp = client.get(f"/projects/{project_id}/files/{file_id}/status", headers=auth_headers)
    assert status_resp.status_code == 404


# ── Analysis endpoints (structure) ──────────────────────────────────────────


def test_key_findings_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Key findings returns 404 when project does not exist."""
    response = client.get("/projects/99999/key_findings", headers=auth_headers)
    assert response.status_code == 404


def test_risks_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Risks returns 404 when project does not exist."""
    response = client.get("/projects/99999/risks", headers=auth_headers)
    assert response.status_code == 404


def test_molecule_returns_404_for_nonexistent_project(client, auth_headers, use_auth_override):
    """Molecule returns 404 when project does not exist."""
    response = client.get("/projects/99999/molecule", headers=auth_headers)
    assert response.status_code == 404


def test_assets_returns_structure_for_existing_project(client, auth_headers, use_auth_override):
    """Assets returns status and assets array for existing empty project."""
    create_resp = client.post("/projects", json={"name": "P1"}, headers=auth_headers)
    project_id = create_resp.json()["id"]
    response = client.get(f"/projects/{project_id}/assets", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "assets" in data
