import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { LoginPage } from "../pages/LoginPage";
import { LeadsPage } from "../pages/LeadsPage";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    apiClient: {
      get: vi.fn(),
      post: vi.fn(),
      patch: vi.fn(),
      delete: vi.fn(),
      interceptors: {
        request: { use: vi.fn() },
        response: { use: vi.fn() },
      },
    },
  };
});

describe("Bizentrix LMS Frontend Components", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("renders LoginPage and validates empty form submission", async () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    expect(screen.getByText("Bizentrix AI SalesOS")).toBeInTheDocument();
    const submitBtn = screen.getByRole("button", { name: /sign in/i });
    await userEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/please enter your email/i)).toBeInTheDocument();
      expect(screen.getByText(/please enter your password/i)).toBeInTheDocument();
    });
  });

  it("submits login credentials to /auth/login/", async () => {
    const mockedPost = vi.mocked(apiClient.post).mockResolvedValueOnce({
      data: { access: "acc-123", refresh: "ref-123" },
    });
    const mockedGet = vi.mocked(apiClient.get).mockResolvedValueOnce({
      data: {
        user: { id: "u1", email: "admin@bizentrix.com", full_name: "Admin", is_platform_admin: true },
        organizations: [{ id: "o1", name: "Bizentrix", code: "BIZ", slug: "biz", is_active: true, role_code: "organization_admin" }],
        projects: [{ id: "p1", organization_id: "o1", organization_name: "Bizentrix", name: "HMS", code: "HMS", slug: "hms", is_active: true, role_code: "project_admin", permissions: ["lead.view_all", "lead.create"], last_accessed_at: null }],
      },
    });

    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    const user = userEvent.setup({ delay: null });
    await user.type(screen.getByPlaceholderText("you@company.com"), "admin@bizentrix.com");
    await user.type(screen.getByPlaceholderText("Enter password"), "Bizentrix@2026!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledWith("/auth/login/", {
        email: "admin@bizentrix.com",
        password: "Bizentrix@2026!",
      });
      expect(mockedGet).toHaveBeenCalledWith("/auth/profile/");
    });
  });

  it("prompts for MFA verification code when login returns mfa_required", async () => {
    vi.mocked(apiClient.post).mockResolvedValueOnce({
      data: { mfa_required: true, mfa_token: "signed-mfa-token" },
    });

    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    const user = userEvent.setup({ delay: null });
    await user.type(screen.getByPlaceholderText("you@company.com"), "admin@bizentrix.com");
    await user.type(screen.getByPlaceholderText("Enter password"), "Bizentrix@2026!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Two-Factor Verification Required")).toBeInTheDocument();
      expect(screen.getByPlaceholderText("123456 or XXXX-XXXX")).toBeInTheDocument();
    });
  });

  it("shows workspace selection prompt on LeadsPage when no active project is selected", () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <LeadsPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );
    expect(screen.getByText(/select an active project/i)).toBeInTheDocument();
  });
});
