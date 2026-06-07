"""Tests for auth endpoints (signup, login, refresh) using local SQLite + JWT."""


# ── POST /signup ──────────────────────────────────────────────────────────────


def test_signup_success_returns_user_id(client):
    resp = client.post("/signup", json={"email": "signup_ok@example.com", "password": "secure123"})
    assert resp.status_code == 200
    data = resp.json()
    assert "user_id" in data
    assert "message" in data


def test_signup_duplicate_email_returns_400(client):
    client.post("/signup", json={"email": "signup_dup@example.com", "password": "pass1"})
    resp = client.post("/signup", json={"email": "signup_dup@example.com", "password": "pass2"})
    assert resp.status_code == 400
    assert "Signup failed" in resp.json()["detail"]


def test_signup_missing_email_returns_422(client):
    resp = client.post("/signup", json={"password": "pass"})
    assert resp.status_code == 422


def test_signup_missing_password_returns_422(client):
    resp = client.post("/signup", json={"email": "test@example.com"})
    assert resp.status_code == 422


# ── POST /login ───────────────────────────────────────────────────────────────


def test_login_success_returns_token(client):
    client.post("/signup", json={"email": "login_ok@example.com", "password": "correct"})
    resp = client.post("/login", json={"email": "login_ok@example.com", "password": "correct"})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_login_wrong_password_returns_401(client):
    client.post("/signup", json={"email": "login_bad@example.com", "password": "correct"})
    resp = client.post("/login", json={"email": "login_bad@example.com", "password": "wrong"})
    assert resp.status_code == 401
    assert "Invalid credentials" in resp.json()["detail"]


def test_login_unknown_email_returns_401(client):
    resp = client.post("/login", json={"email": "nobody_here@example.com", "password": "pass"})
    assert resp.status_code == 401


def test_login_missing_fields_returns_422(client):
    resp = client.post("/login", json={"email": "user@example.com"})
    assert resp.status_code == 422


# ── POST /refresh ─────────────────────────────────────────────────────────────


def test_refresh_success_returns_new_token(client):
    client.post("/signup", json={"email": "refresh_ok@example.com", "password": "pass"})
    login_resp = client.post("/login", json={"email": "refresh_ok@example.com", "password": "pass"})
    refresh_token = login_resp.json()["refresh_token"]
    resp = client.post("/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_refresh_invalid_token_returns_401(client):
    resp = client.post("/refresh", json={"refresh_token": "not.a.valid.jwt"})
    assert resp.status_code == 401
