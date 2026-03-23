"""Tests for auth endpoints (signup, login, refresh).

Supabase client is mocked at the endpoint import level.
"""

from unittest.mock import MagicMock, patch


# ── Helpers ───────────────────────────────────────────────────────────────────


def _mock_supabase_signup_success(user_id="new-user-id"):
    mock = MagicMock()
    mock.auth.sign_up.return_value = MagicMock(user=MagicMock(id=user_id))
    return mock


def _mock_supabase_signup_failure(message="User already registered"):
    mock = MagicMock()
    mock.auth.sign_up.side_effect = Exception(message)
    return mock


def _mock_supabase_login_success():
    session = MagicMock(access_token="access-123", refresh_token="refresh-abc", expires_in=3600)
    mock = MagicMock()
    mock.auth.sign_in_with_password.return_value = MagicMock(session=session)
    return mock


def _mock_supabase_login_failure(message="Invalid login credentials"):
    mock = MagicMock()
    mock.auth.sign_in_with_password.side_effect = Exception(message)
    return mock


# ── POST /signup ──────────────────────────────────────────────────────────────


def test_signup_success_returns_user_id(client):
    with patch("app.api.endpoints.auth.supabase", _mock_supabase_signup_success("uid-42")):
        resp = client.post("/signup", json={"email": "new@example.com", "password": "secure123"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user_id"] == "uid-42"
    assert "message" in data


def test_signup_duplicate_email_returns_400(client):
    with patch("app.api.endpoints.auth.supabase", _mock_supabase_signup_failure()):
        resp = client.post("/signup", json={"email": "existing@example.com", "password": "pass"})
    assert resp.status_code == 400
    assert "Signup failed" in resp.json()["detail"]


def test_signup_missing_email_returns_422(client):
    resp = client.post("/signup", json={"password": "pass"})
    assert resp.status_code == 422


def test_signup_missing_password_returns_422(client):
    resp = client.post("/signup", json={"email": "test@example.com"})
    assert resp.status_code == 422


# ── POST /login ───────────────────────────────────────────────────────────────


def test_login_success_returns_tokens(client):
    with patch("app.api.endpoints.auth.supabase", _mock_supabase_login_success()):
        resp = client.post("/login", json={"email": "user@example.com", "password": "correct"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token"] == "access-123"
    assert data["refresh_token"] == "refresh-abc"
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 3600


def test_login_wrong_password_returns_401(client):
    with patch("app.api.endpoints.auth.supabase", _mock_supabase_login_failure()):
        resp = client.post("/login", json={"email": "user@example.com", "password": "wrong"})
    assert resp.status_code == 401
    assert "Invalid credentials" in resp.json()["detail"]


def test_login_missing_fields_returns_422(client):
    resp = client.post("/login", json={"email": "user@example.com"})
    assert resp.status_code == 422


# ── POST /refresh ─────────────────────────────────────────────────────────────


def test_refresh_success_returns_new_tokens(client):
    session = MagicMock(access_token="new-access", refresh_token="new-refresh", expires_in=3600)
    mock_supabase = MagicMock()
    mock_supabase.auth.refresh_session.return_value = MagicMock(session=session)
    with patch("app.api.endpoints.auth.supabase", mock_supabase):
        resp = client.post("/refresh", json={"refresh_token": "old-refresh"})
    assert resp.status_code == 200
    assert resp.json()["access_token"] == "new-access"


def test_refresh_invalid_token_returns_401(client):
    mock_supabase = MagicMock()
    mock_supabase.auth.refresh_session.side_effect = Exception("invalid token")
    with patch("app.api.endpoints.auth.supabase", mock_supabase):
        resp = client.post("/refresh", json={"refresh_token": "bad-token"})
    assert resp.status_code == 401
