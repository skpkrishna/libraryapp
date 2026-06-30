import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import React from "react";
import { PermissionGate } from "./PermissionGate";

const { mockUseAuth } = vi.hoisted(() => ({
  mockUseAuth: vi.fn(),
}));

// Mock useAuth
vi.mock("@/lib/auth/useAuth", () => ({
  useAuth: () => mockUseAuth(),
}));

describe("PermissionGate", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders children when user has permission for the action", () => {
    mockUseAuth.mockReturnValue({
      user: { user_id: "u1", role: "admin", exp: 9999999999, iat: 1000000000 },
    });

    render(
      <PermissionGate action="create_book">
        <button data-testid="create-btn">Create Book</button>
      </PermissionGate>
    );

    expect(screen.getByTestId("create-btn")).toBeInTheDocument();
  });

  it("hides children when user lacks permission for the action", () => {
    mockUseAuth.mockReturnValue({
      user: { user_id: "u1", role: "member", exp: 9999999999, iat: 1000000000 },
    });

    const { container } = render(
      <PermissionGate action="create_book">
        <button data-testid="create-btn">Create Book</button>
      </PermissionGate>
    );

    expect(screen.queryByTestId("create-btn")).not.toBeInTheDocument();
    expect(container.innerHTML).toBe("");
  });

  it("renders fallback when user lacks permission", () => {
    mockUseAuth.mockReturnValue({
      user: { user_id: "u1", role: "member", exp: 9999999999, iat: 1000000000 },
    });

    render(
      <PermissionGate action="delete_book" fallback={<span data-testid="fallback">No access</span>}>
        <button data-testid="delete-btn">Delete</button>
      </PermissionGate>
    );

    expect(screen.queryByTestId("delete-btn")).not.toBeInTheDocument();
    expect(screen.getByTestId("fallback")).toBeInTheDocument();
  });

  it("hides children when user is null", () => {
    mockUseAuth.mockReturnValue({
      user: null,
    });

    const { container } = render(
      <PermissionGate action="create_book">
        <button data-testid="create-btn">Create Book</button>
      </PermissionGate>
    );

    expect(screen.queryByTestId("create-btn")).not.toBeInTheDocument();
    expect(container.innerHTML).toBe("");
  });

  it("staff can perform staff-level actions", () => {
    mockUseAuth.mockReturnValue({
      user: { user_id: "u2", role: "staff", exp: 9999999999, iat: 1000000000 },
    });

    render(
      <PermissionGate action="edit_book">
        <button data-testid="edit-btn">Edit Book</button>
      </PermissionGate>
    );

    expect(screen.getByTestId("edit-btn")).toBeInTheDocument();
  });

  it("staff cannot perform admin-only actions", () => {
    mockUseAuth.mockReturnValue({
      user: { user_id: "u2", role: "staff", exp: 9999999999, iat: 1000000000 },
    });

    const { container } = render(
      <PermissionGate action="register_users">
        <button data-testid="register-btn">Register User</button>
      </PermissionGate>
    );

    expect(screen.queryByTestId("register-btn")).not.toBeInTheDocument();
    expect(container.innerHTML).toBe("");
  });
});
