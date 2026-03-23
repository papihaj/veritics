"""Tests for analysis endpoints (molecule, clinical, risks, etc.).

Tests both the 404 (already covered in test_api.py) AND the happy-path
when a project exists. RAG service calls are mocked to return empty lists/None
so these tests verify endpoint shape, not intelligence.
"""

from unittest.mock import patch

import pytest


# ── Helpers ───────────────────────────────────────────────────────────────────


def _create_project(client, auth_headers):
    resp = client.post("/projects", json={"name": "Analysis Test"}, headers=auth_headers)
    assert resp.status_code == 200
    return resp.json()["id"]


# ── key_findings ──────────────────────────────────────────────────────────────


def test_key_findings_200_for_existing_project(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_key_findings", return_value=([], "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/key_findings", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "key_findings" in data
    assert "status" in data
    assert isinstance(data["key_findings"], list)


def test_key_findings_status_field_is_string(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_key_findings", return_value=([], "processing")):
        resp = client.get(f"/projects/{project_id}/key_findings", headers=auth_headers)
    assert resp.json()["status"] == "processing"


# ── risks ─────────────────────────────────────────────────────────────────────


def test_risks_200_for_existing_project(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_risks", return_value=([], "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/risks", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "risks" in data
    assert "status" in data
    assert isinstance(data["risks"], list)


def test_risks_returns_items_when_rag_provides_data(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    mock_risks = [{"id": 1, "content": "Hepatotoxicity risk observed", "severity": "High"}]
    with patch("app.services.rag_service.get_risks", return_value=(mock_risks, "ready")):
        resp = client.get(f"/projects/{project_id}/risks", headers=auth_headers)
    data = resp.json()
    assert data["status"] == "ready"
    assert len(data["risks"]) == 1
    assert data["risks"][0]["content"] == "Hepatotoxicity risk observed"


# ── molecule ──────────────────────────────────────────────────────────────────


def test_molecule_200_for_existing_project_with_no_data(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_molecule_data", return_value=(None, "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/molecule", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "molecule" in data
    assert "status" in data
    assert data["molecule"] is None


def test_molecule_returns_data_when_available(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    mock_mol = {"name": "Semaglutide", "phase": "III", "indication": "Type 2 Diabetes"}
    with patch("app.services.rag_service.get_molecule_data", return_value=(mock_mol, "ready")):
        resp = client.get(f"/projects/{project_id}/molecule", headers=auth_headers)
    data = resp.json()
    assert data["status"] == "ready"
    assert data["molecule"]["name"] == "Semaglutide"


# ── clinical_highlights ───────────────────────────────────────────────────────


def test_clinical_highlights_200_for_existing_project(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_clinical_highlights", return_value=([], "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/clinical_highlights", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "clinical_highlights" in data
    assert isinstance(data["clinical_highlights"], list)


# ── strategic_highlights ──────────────────────────────────────────────────────


def test_strategic_highlights_200_for_existing_project(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_strategic_highlights", return_value=([], "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/strategic_highlights", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "strategic_highlights" in data
    assert isinstance(data["strategic_highlights"], list)


# ── assets ────────────────────────────────────────────────────────────────────


def test_assets_200_for_existing_project(client, auth_headers, use_auth_override):
    project_id = _create_project(client, auth_headers)
    with patch("app.services.rag_service.get_asset_sections", return_value=([], "awaiting_tags")):
        resp = client.get(f"/projects/{project_id}/assets", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "assets" in data
    assert "status" in data
