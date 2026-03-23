/**
 * Component tests for Login, Signup, and ProtectedRoute.
 *
 * Uses @testing-library/react + @testing-library/user-event for interaction.
 * useAuth is mocked via vi.mock to control auth state without real network calls.
 */

import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import React from "react";

// ── Mock useAuth ──────────────────────────────────────────────────────────────

const mockLogin = vi.fn();
const mockSignup = vi.fn();
const mockLogout = vi.fn();

const mockAuthState = {
  user: null as { email: string } | null,
  isAuthenticated: false,
  isLoading: false,
  login: mockLogin,
  signup: mockSignup,
  logout: mockLogout,
};

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => mockAuthState,
  AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

// Import components AFTER mocking
import Login from "@/pages/Login";
import Signup from "@/pages/Signup";
import { ProtectedRoute } from "@/components/ProtectedRoute";

// ── Helpers ───────────────────────────────────────────────────────────────────

function renderLogin(initialPath = "/login") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<div>Home</div>} />
      </Routes>
    </MemoryRouter>
  );
}

function renderSignup() {
  return render(
    <MemoryRouter initialEntries={["/signup"]}>
      <Routes>
        <Route path="/signup" element={<Signup />} />
        <Route path="/" element={<div>Home</div>} />
        <Route path="/login" element={<div>Login Page</div>} />
      </Routes>
    </MemoryRouter>
  );
}

function renderProtectedRoute(authenticated: boolean, loading = false) {
  mockAuthState.isAuthenticated = authenticated;
  mockAuthState.isLoading = loading;
  mockAuthState.user = authenticated ? { email: "user@example.com" } : null;

  return render(
    <MemoryRouter initialEntries={["/protected"]}>
      <Routes>
        <Route
          path="/protected"
          element={
            <ProtectedRoute>
              <div>Protected Content</div>
            </ProtectedRoute>
          }
        />
        <Route path="/login" element={<div>Login Page</div>} />
      </Routes>
    </MemoryRouter>
  );
}

// ── Login component ───────────────────────────────────────────────────────────

describe("Login", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuthState.isAuthenticated = false;
    mockAuthState.isLoading = false;
    mockAuthState.user = null;
  });

  it("renders email and password inputs", () => {
    renderLogin();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
  });

  it("renders Sign in button", () => {
    renderLogin();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("calls login with email and password on submit", async () => {
    mockLogin.mockResolvedValue(undefined);
    const user = userEvent.setup();
    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/password/i), "mypassword");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("test@example.com", "mypassword");
    });
  });

  it("shows error message when login throws", async () => {
    mockLogin.mockRejectedValue(new Error("Invalid credentials"));
    const user = userEvent.setup();
    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "bad@example.com");
    await user.type(screen.getByLabelText(/password/i), "wrong");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/invalid credentials/i)).toBeInTheDocument();
    });
  });

  it("disables inputs while loading", async () => {
    let resolveLogin: () => void;
    mockLogin.mockReturnValue(new Promise((res) => { resolveLogin = res; }));
    const user = userEvent.setup();
    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "a@b.com");
    await user.type(screen.getByLabelText(/password/i), "pass");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByLabelText(/email/i)).toBeDisabled();
    });

    resolveLogin!();
  });
});

// ── Signup component ──────────────────────────────────────────────────────────

describe("Signup", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders email, password, and confirm password fields", () => {
    renderSignup();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    // At least two password-type inputs (password + confirm)
    const passwordInputs = screen.getAllByDisplayValue("");
    expect(passwordInputs.length).toBeGreaterThanOrEqual(2);
  });

  it("shows error when passwords do not match", async () => {
    const user = userEvent.setup();
    renderSignup();

    await user.type(screen.getByLabelText(/email/i), "new@example.com");
    // Type different passwords
    const passwordFields = screen.getAllByPlaceholderText(/password/i);
    await user.type(passwordFields[0], "password123");
    await user.type(passwordFields[1], "different456");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    });
  });

  it("calls signup on valid submission", async () => {
    mockSignup.mockResolvedValue(undefined);
    const user = userEvent.setup();
    renderSignup();

    await user.type(screen.getByLabelText(/email/i), "new@example.com");
    const passwordFields = screen.getAllByPlaceholderText(/password/i);
    await user.type(passwordFields[0], "securepass");
    await user.type(passwordFields[1], "securepass");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(mockSignup).toHaveBeenCalledWith("new@example.com", "securepass");
    });
  });
});

// ── ProtectedRoute ────────────────────────────────────────────────────────────

describe("ProtectedRoute", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders children when authenticated", () => {
    renderProtectedRoute(true);
    expect(screen.getByText("Protected Content")).toBeInTheDocument();
  });

  it("redirects to /login when not authenticated", () => {
    renderProtectedRoute(false);
    expect(screen.queryByText("Protected Content")).not.toBeInTheDocument();
    expect(screen.getByText("Login Page")).toBeInTheDocument();
  });

  it("shows loading state when isLoading is true", () => {
    renderProtectedRoute(false, true);
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });
});
