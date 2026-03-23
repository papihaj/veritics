/**
 * Unit tests for src/lib/api.ts
 *
 * Tests token management helpers, fetchWithAuth behavior (via authApi/projectsApi),
 * and ApiError class — all without making real network requests.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  getToken,
  setToken,
  getRefreshToken,
  setRefreshToken,
  removeToken,
  ApiError,
  authApi,
} from "@/lib/api";

// ── Token management ──────────────────────────────────────────────────────────

describe("token management", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("getToken returns null when not set", () => {
    expect(getToken()).toBeNull();
  });

  it("setToken/getToken round-trips correctly", () => {
    setToken("test-access-token");
    expect(getToken()).toBe("test-access-token");
  });

  it("getRefreshToken returns null when not set", () => {
    expect(getRefreshToken()).toBeNull();
  });

  it("setRefreshToken/getRefreshToken round-trips correctly", () => {
    setRefreshToken("test-refresh-token");
    expect(getRefreshToken()).toBe("test-refresh-token");
  });

  it("removeToken clears both tokens", () => {
    setToken("access");
    setRefreshToken("refresh");
    removeToken();
    expect(getToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
  });
});

// ── ApiError ──────────────────────────────────────────────────────────────────

describe("ApiError", () => {
  it("has correct name", () => {
    const err = new ApiError(404, "Not found");
    expect(err.name).toBe("ApiError");
  });

  it("stores status code", () => {
    const err = new ApiError(403, "Forbidden");
    expect(err.status).toBe(403);
  });

  it("stores message", () => {
    const err = new ApiError(500, "Server error");
    expect(err.message).toBe("Server error");
  });

  it("is instance of Error", () => {
    expect(new ApiError(400, "bad")).toBeInstanceOf(Error);
  });
});

// ── fetchWithAuth (via authApi.signup) ────────────────────────────────────────

describe("fetchWithAuth", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("injects Authorization header when token is set", async () => {
    setToken("my-bearer-token");

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ message: "ok", user_id: "123" }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await authApi.signup({ email: "a@b.com", password: "pass" });

    const calledHeaders = mockFetch.mock.calls[0][1].headers;
    expect(calledHeaders["Authorization"]).toBe("Bearer my-bearer-token");
  });

  it("does not inject Authorization header when no token", async () => {
    // No token set
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ message: "ok", user_id: "123" }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await authApi.signup({ email: "a@b.com", password: "pass" });

    const calledHeaders = mockFetch.mock.calls[0][1].headers;
    expect(calledHeaders["Authorization"]).toBeUndefined();
  });

  it("throws ApiError on non-ok response", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ detail: "Signup failed: User already registered" }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await expect(authApi.signup({ email: "a@b.com", password: "pass" })).rejects.toBeInstanceOf(
      ApiError
    );
  });

  it("sets Content-Type application/json for JSON bodies", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ message: "ok", user_id: "123" }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await authApi.signup({ email: "a@b.com", password: "pass" });

    const calledHeaders = mockFetch.mock.calls[0][1].headers;
    expect(calledHeaders["Content-Type"]).toBe("application/json");
  });
});

// ── authApi.login ─────────────────────────────────────────────────────────────

describe("authApi.login", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("stores access_token and refresh_token in localStorage on success", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        access_token: "tok-123",
        refresh_token: "ref-456",
        token_type: "bearer",
        expires_in: 3600,
      }),
    });
    vi.stubGlobal("fetch", mockFetch);

    await authApi.login({ email: "user@test.com", password: "pass" });

    expect(getToken()).toBe("tok-123");
    expect(getRefreshToken()).toBe("ref-456");
  });
});
