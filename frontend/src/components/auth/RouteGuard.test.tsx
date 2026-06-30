import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import React from "react";
import { RouteGuard } from "./RouteGuard";

const { mockReplace, mockToastError, mockUseAuth } = vi.hoisted(() => ({
  mockReplace: vi.fn(),
  mockToastError: vi.fn(),
  mockUseAuth: vi.fn(),
}));

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: mockReplace,
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  }),
  usePathname: () => "/books/manage",
}));

// Mock sonner
vi.mock("sonner", () => ({
  toast: {
    error: mockToastError,
    success: vi.fn(),
  },
}));

// Mock useAuth
vi.mock("@/lib/auth/useAuth", () => ({
  useAuth: () => mockUseAuth(),
}));

describe("RouteGuard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("redirects unauthenticated users to /login and renders nothing", () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: false,
      user: null,
    });

    const { container } = render(
      <RouteGuard allowedRoles={["staff", "admin"]}>
        <div data-testid="protected">Protected Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith("/login");
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("protected")).not.toBeInTheDocument();
  });

  it("redirects users with insufficient role to /dashboard and shows toast", () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      user: { user_id: "u1", role: "member", exp: 9999999999, iat: 1000000000 },
    });

    const { container } = render(
      <RouteGuard allowedRoles={["staff", "admin"]}>
        <div data-testid="protected">Protected Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith("/dashboard");
    expect(mockToastError).toHaveBeenCalledWith("Insufficient permissions");
    expect(container.innerHTML).toBe("");
    expect(screen.queryByTestId("protected")).not.toBeInTheDocument();
  });

  it("renders children when user is authenticated and has allowed role", () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      user: { user_id: "u1", role: "admin", exp: 9999999999, iat: 1000000000 },
    });

    render(
      <RouteGuard allowedRoles={["staff", "admin"]}>
        <div data-testid="protected">Protected Content</div>
      </RouteGuard>
    );

    expect(screen.getByTestId("protected")).toBeInTheDocument();
    expect(screen.getByText("Protected Content")).toBeInTheDocument();
    expect(mockReplace).not.toHaveBeenCalled();
    expect(mockToastError).not.toHaveBeenCalled();
  });

  it("renders children for staff user when staff is in allowedRoles", () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      user: { user_id: "u2", role: "staff", exp: 9999999999, iat: 1000000000 },
    });

    render(
      <RouteGuard allowedRoles={["staff", "admin"]}>
        <div data-testid="content">Staff Content</div>
      </RouteGuard>
    );

    expect(screen.getByTestId("content")).toBeInTheDocument();
  });

  it("denies admin-only route to staff user", () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      user: { user_id: "u2", role: "staff", exp: 9999999999, iat: 1000000000 },
    });

    const { container } = render(
      <RouteGuard allowedRoles={["admin"]}>
        <div data-testid="admin-only">Admin Only Content</div>
      </RouteGuard>
    );

    expect(mockReplace).toHaveBeenCalledWith("/dashboard");
    expect(mockToastError).toHaveBeenCalledWith("Insufficient permissions");
    expect(container.innerHTML).toBe("");
  });
});
