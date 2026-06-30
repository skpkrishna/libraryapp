import type { Role } from "@/types/auth";

/**
 * Role hierarchy (higher index = more privileges).
 */
export const ROLE_HIERARCHY: Record<Role, number> = {
  member: 0,
  staff: 1,
  admin: 2,
};

/**
 * Navigation items per role.
 */
export interface NavItem {
  label: string;
  path: string;
}

const MEMBER_NAV: NavItem[] = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Book Catalog", path: "/books" },
  { label: "Profile", path: "/profile" },
];

const STAFF_NAV: NavItem[] = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Book Catalog", path: "/books" },
  { label: "Book Management", path: "/books/manage" },
  { label: "Borrow Management", path: "/borrows" },
  { label: "Member Management", path: "/members" },
  { label: "Profile", path: "/profile" },
];

const ADMIN_NAV: NavItem[] = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Book Catalog", path: "/books" },
  { label: "Book Management", path: "/books/manage" },
  { label: "Borrow Management", path: "/borrows" },
  { label: "Member Management", path: "/members" },
  { label: "User Registration", path: "/register" },
  { label: "Profile", path: "/profile" },
];

export const NAVIGATION_ITEMS: Record<Role, NavItem[]> = {
  member: MEMBER_NAV,
  staff: STAFF_NAV,
  admin: ADMIN_NAV,
};

/**
 * Route access permissions — which roles can access which route paths.
 */
const ROUTE_PERMISSIONS: Record<string, Role[]> = {
  "/dashboard": ["member", "staff", "admin"],
  "/books": ["member", "staff", "admin"],
  "/books/manage": ["staff", "admin"],
  "/borrows": ["staff", "admin"],
  "/members": ["staff", "admin"],
  "/register": ["admin"],
  "/profile": ["member", "staff", "admin"],
};

/**
 * Action permissions — which roles can perform which actions.
 */
const ACTION_PERMISSIONS: Record<string, Role[]> = {
  create_book: ["staff", "admin"],
  edit_book: ["staff", "admin"],
  delete_book: ["staff", "admin"],
  manage_members: ["staff", "admin"],
  register_users: ["admin"],
  borrow_book: ["member", "staff", "admin"],
  return_book: ["member", "staff", "admin"],
};

/**
 * Checks whether a role can access a given route.
 * Routes not explicitly listed are considered accessible by all authenticated users.
 */
export function canAccessRoute(role: Role, route: string): boolean {
  // Normalize: strip dynamic segments for matching (e.g., /books/123 → /books)
  // Check exact match first, then prefix match
  const allowedRoles = ROUTE_PERMISSIONS[route];
  if (allowedRoles) {
    return allowedRoles.includes(role);
  }

  // Check parent routes for dynamic paths (e.g., /members/123 → /members)
  for (const [routePattern, roles] of Object.entries(ROUTE_PERMISSIONS)) {
    if (route.startsWith(routePattern + "/")) {
      return roles.includes(role);
    }
  }

  // Routes not listed are accessible to all authenticated users
  return true;
}

/**
 * Checks whether a role can perform a given action.
 * Actions not explicitly listed are considered denied.
 */
export function canPerformAction(role: Role, action: string): boolean {
  const allowedRoles = ACTION_PERMISSIONS[action];
  if (!allowedRoles) {
    return false;
  }
  return allowedRoles.includes(role);
}
