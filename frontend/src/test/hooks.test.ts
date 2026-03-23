/**
 * Tests for React hooks in src/hooks/useProjects.ts
 * and AuthContext in src/context/AuthContext.tsx.
 *
 * Uses renderHook + QueryClientProvider wrapper.
 * projectsApi is mocked via vi.mock to avoid real network calls.
 */

import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import { MemoryRouter } from "react-router-dom";

// Mock only network-bound parts; keep real token helpers so localStorage round-trips work
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    // Keep real: getToken, setToken, getRefreshToken, setRefreshToken, removeToken
    projectsApi: {
      ...actual.projectsApi,
      list: vi.fn().mockResolvedValue({ projects: [] }),
      create: vi.fn(),
      delete: vi.fn(),
    },
    authApi: {
      login: vi.fn().mockResolvedValue({
        access_token: "fake-token",
        refresh_token: "fake-refresh",
        token_type: "bearer",
        expires_in: 3600,
      }),
      signup: vi.fn().mockResolvedValue({ message: "ok", user_id: "uid-1" }),
      logout: vi.fn(),
    },
  };
});

import { useProjects } from "@/hooks/useProjects";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { projectsApi, authApi } from "@/lib/api";

// ── Test wrapper helpers ──────────────────────────────────────────────────────

function makeQueryWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }: { children: React.ReactNode }) =>
    React.createElement(QueryClientProvider, { client: queryClient }, children);
}

function makeAuthWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }: { children: React.ReactNode }) =>
    React.createElement(
      MemoryRouter,
      {},
      React.createElement(
        QueryClientProvider,
        { client: queryClient },
        React.createElement(AuthProvider, {}, children)
      )
    );
}

// ── useProjects ───────────────────────────────────────────────────────────────

describe("useProjects", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (projectsApi.list as ReturnType<typeof vi.fn>).mockResolvedValue({ projects: [] });
  });

  it("returns empty array initially", () => {
    const { result } = renderHook(() => useProjects(), {
      wrapper: makeQueryWrapper(),
    });
    expect(result.current.projects).toEqual([]);
  });

  it("calls projectsApi.list on mount", async () => {
    renderHook(() => useProjects(), { wrapper: makeQueryWrapper() });
    await waitFor(() => {
      expect(projectsApi.list).toHaveBeenCalledTimes(1);
    });
  });

  it("returns projects after successful fetch", async () => {
    const mockProjects = [
      {
        id: 1,
        name: "Drug Study A",
        description: null,
        status: "active" as const,
        team_members: [],
        phase: null,
        created_at: "2026-01-01",
        file_count: 0,
      },
    ];
    (projectsApi.list as ReturnType<typeof vi.fn>).mockResolvedValue({
      projects: mockProjects,
    });

    const { result } = renderHook(() => useProjects(), {
      wrapper: makeQueryWrapper(),
    });

    await waitFor(() => {
      expect(result.current.projects).toHaveLength(1);
    });
    expect(result.current.projects[0].name).toBe("Drug Study A");
  });

  it("exposes isLoading initially", () => {
    const { result } = renderHook(() => useProjects(), {
      wrapper: makeQueryWrapper(),
    });
    expect(typeof result.current.isLoading).toBe("boolean");
  });
});

// ── AuthContext / useAuth ─────────────────────────────────────────────────────

describe("AuthContext", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("isAuthenticated is false when no token or email in localStorage", async () => {
    const { result } = renderHook(() => useAuth(), {
      wrapper: makeAuthWrapper(),
    });

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("isAuthenticated is true when token and email are in localStorage", async () => {
    localStorage.setItem("auth_token", "existing-token");
    localStorage.setItem("user_email", "user@example.com");

    const { result } = renderHook(() => useAuth(), {
      wrapper: makeAuthWrapper(),
    });

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.isAuthenticated).toBe(true);
    expect(result.current.user?.email).toBe("user@example.com");
  });

  it("login sets user and isAuthenticated", async () => {
    const { result } = renderHook(() => useAuth(), {
      wrapper: makeAuthWrapper(),
    });

    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.login("test@example.com", "password");
    });

    expect(result.current.isAuthenticated).toBe(true);
    expect(result.current.user?.email).toBe("test@example.com");
  });

  it("logout clears user and isAuthenticated", async () => {
    localStorage.setItem("auth_token", "some-token");
    localStorage.setItem("user_email", "user@example.com");

    const { result } = renderHook(() => useAuth(), {
      wrapper: makeAuthWrapper(),
    });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.isAuthenticated).toBe(true);

    act(() => {
      result.current.logout();
    });

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("throws when useAuth used outside AuthProvider", () => {
    // renderHook without AuthProvider wrapper
    expect(() =>
      renderHook(() => useAuth())
    ).toThrow("useAuth must be used within an AuthProvider");
  });
});
