// Feature: library-frontend, Property 5: Unauthenticated route protection
// Feature: library-frontend, Property 6: Role-permission UI enforcement
import { describe, it, expect, vi, beforeEach } from "vitest";
import * as fc from "fast-check";
import { render } from "@testing-library/react";
import React from "react";

import { canAccessRoute } from "@/lib/auth/roles";
import type { Role, DecodedToken } from "@/types/auth";

// Use vi.hoisted to define mocks that can be referenced in vi.mock factories
const { mockReplace, mockPathname, mockToastError, mockAuthValue } = vi.hoisted(() => {
  const mockReplace = vi.fn();
  const mockPathname = vi.fn(() => "/dashboard");
  const mockToastError = vi.fn();
  const mockAuthValue = {
    token: null as string | null,
    user: null as any,
    isAuthenticated: false,
    login: vi.fn(),
    logout: vi.fn(),
    refreshToken: vi.fn(),
    apiClient: {} as any,
  };
  return { mockReplace, mockPathname, mockToastError, mockAuthValue };
});

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mockReplace, push: vi.fn() }),
  usePathname: () => mockPathname(),
}));

// Mock sonner toast
vi.mock("sonner", () => ({
  toast: { error: mockToastError },
}));

// Mock useAuth
vi.mock("@/lib/auth/useAuth", () => ({
  useAuth: () => mockAuthValue,
}));

import { RouteGuard } from "./RouteGuard";

const ALL_ROLES: Role[] = ["admin", "staff", "member"];

/**
 * Property 5: Unauthenticated route protection
 *
 * *For any* route path that is not `/login`, if no valid token is present in the auth context,
 * the route guard SHALL redirect to `/login`.
 *
 * **Validates: Requirements 2.5**
 */
describe("Property 5: Unauthenticated route protection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Generator for non-login route paths
  const nonLoginPathArbitrary = fc
    .stringMatching(/^\/[a-z][a-z0-9/]*$/)
    .filter((path) => path !== "/login" && path.length >= 2 && path.length <= 50);

  it("should not render children when unauthenticated for any non-login route", () => {
    fc.assert(
      fc.property(
        nonLoginPathArbitrary,
        fc.constantFrom(...ALL_ROLES),
        (path, allowedRole) => {
          // Set up unauthenticated state
          mockAuthValue.isAuthenticated = false;
          mockAuthValue.token = null;
          mockAuthValue.user = null;
          mockPathname.mockReturnValue(path);
          mockReplace.mockClear();

          const { container } = render(
            <RouteGuard allowedRoles={[allowedRole]}>
              <div data-testid="protected-content">Secret Content</div>
            </RouteGuard>
          );

          // Children should NOT be rendered
          expect(container.innerHTML).not.toContain("Secret Content");
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should call router.replace('/login') when unauthenticated for any non-login route", () => {
    fc.assert(
      fc.property(nonLoginPathArbitrary, (path) => {
        // Set up unauthenticated state
        mockAuthValue.isAuthenticated = false;
        mockAuthValue.token = null;
        mockAuthValue.user = null;
        mockPathname.mockReturnValue(path);
        mockReplace.mockClear();

        render(
          <RouteGuard allowedRoles={["member", "staff", "admin"]}>
            <div>Protected</div>
          </RouteGuard>
        );

        // Should redirect to /login
        expect(mockReplace).toHaveBeenCalledWith("/login");
      }),
      { numRuns: 100 }
    );
  });
});

/**
 * Property 6: Role-permission UI enforcement
 *
 * *For any* user role and route combination, if the route requires a higher role than
 * the user's current role, the RouteGuard SHALL NOT render children.
 *
 * **Validates: Requirements 2.6, 2.7**
 */
describe("Property 6: Role-permission UI enforcement", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Defined route/permission combos from the roles module
  const protectedRoutes: Array<{ path: string; allowedRoles: Role[] }> = [
    { path: "/dashboard", allowedRoles: ["member", "staff", "admin"] },
    { path: "/books", allowedRoles: ["member", "staff", "admin"] },
    { path: "/books/manage", allowedRoles: ["staff", "admin"] },
    { path: "/borrows", allowedRoles: ["staff", "admin"] },
    { path: "/members", allowedRoles: ["staff", "admin"] },
    { path: "/register", allowedRoles: ["admin"] },
    { path: "/profile", allowedRoles: ["member", "staff", "admin"] },
  ];

  // Generate (role, route) pairs
  const roleRouteArbitrary = fc.record({
    role: fc.constantFrom<Role>("admin", "staff", "member"),
    routeIndex: fc.integer({ min: 0, max: protectedRoutes.length - 1 }),
  });

  it("should not render children when role is insufficient for the route", () => {
    fc.assert(
      fc.property(roleRouteArbitrary, ({ role, routeIndex }) => {
        const route = protectedRoutes[routeIndex];
        const hasAccess = canAccessRoute(role, route.path);

        // Set up authenticated state with the specified role
        mockAuthValue.isAuthenticated = true;
        mockAuthValue.token = "mock-token";
        mockAuthValue.user = {
          user_id: "user-123",
          role,
          exp: Math.floor(Date.now() / 1000) + 3600,
          iat: Math.floor(Date.now() / 1000),
        };
        mockPathname.mockReturnValue(route.path);
        mockReplace.mockClear();
        mockToastError.mockClear();

        const { container } = render(
          <RouteGuard allowedRoles={route.allowedRoles}>
            <div data-testid="protected-content">Protected Content</div>
          </RouteGuard>
        );

        if (!hasAccess) {
          // Children should NOT be rendered when role is insufficient
          expect(container.innerHTML).not.toContain("Protected Content");
        } else {
          // Children SHOULD be rendered when role has access
          expect(container.innerHTML).toContain("Protected Content");
        }
      }),
      { numRuns: 100 }
    );
  });

  it("should redirect to dashboard with toast when role is insufficient", () => {
    // Only test combinations where access is denied
    const deniedCombos: Array<{ role: Role; route: typeof protectedRoutes[number] }> = [];
    for (const role of ALL_ROLES) {
      for (const route of protectedRoutes) {
        if (!canAccessRoute(role, route.path)) {
          deniedCombos.push({ role, route });
        }
      }
    }

    // Only run if there are denied combos (there should be)
    if (deniedCombos.length === 0) return;

    const deniedArbitrary = fc.constantFrom(...deniedCombos);

    fc.assert(
      fc.property(deniedArbitrary, ({ role, route }) => {
        mockAuthValue.isAuthenticated = true;
        mockAuthValue.token = "mock-token";
        mockAuthValue.user = {
          user_id: "user-456",
          role,
          exp: Math.floor(Date.now() / 1000) + 3600,
          iat: Math.floor(Date.now() / 1000),
        };
        mockPathname.mockReturnValue(route.path);
        mockReplace.mockClear();
        mockToastError.mockClear();

        render(
          <RouteGuard allowedRoles={route.allowedRoles}>
            <div>Protected</div>
          </RouteGuard>
        );

        // Should redirect to /dashboard
        expect(mockReplace).toHaveBeenCalledWith("/dashboard");
        // Should show insufficient permissions toast
        expect(mockToastError).toHaveBeenCalledWith("Insufficient permissions");
      }),
      { numRuns: 100 }
    );
  });

  it("should render children when authenticated user has the required role", () => {
    // Only test combinations where access is granted
    const allowedCombos: Array<{ role: Role; route: typeof protectedRoutes[number] }> = [];
    for (const role of ALL_ROLES) {
      for (const route of protectedRoutes) {
        if (canAccessRoute(role, route.path)) {
          allowedCombos.push({ role, route });
        }
      }
    }

    const allowedArbitrary = fc.constantFrom(...allowedCombos);

    fc.assert(
      fc.property(allowedArbitrary, ({ role, route }) => {
        mockAuthValue.isAuthenticated = true;
        mockAuthValue.token = "mock-token";
        mockAuthValue.user = {
          user_id: "user-789",
          role,
          exp: Math.floor(Date.now() / 1000) + 3600,
          iat: Math.floor(Date.now() / 1000),
        };
        mockPathname.mockReturnValue(route.path);
        mockReplace.mockClear();
        mockToastError.mockClear();

        const { container } = render(
          <RouteGuard allowedRoles={route.allowedRoles}>
            <div data-testid="allowed-content">Allowed Content</div>
          </RouteGuard>
        );

        // Children SHOULD be rendered
        expect(container.innerHTML).toContain("Allowed Content");
        // Should NOT redirect
        expect(mockReplace).not.toHaveBeenCalled();
      }),
      { numRuns: 100 }
    );
  });
});
