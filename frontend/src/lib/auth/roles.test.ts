import { describe, it, expect } from "vitest";
import {
  ROLE_HIERARCHY,
  NAVIGATION_ITEMS,
  canAccessRoute,
  canPerformAction,
} from "./roles";
import type { Role } from "@/types/auth";

describe("ROLE_HIERARCHY", () => {
  it("defines admin > staff > member", () => {
    expect(ROLE_HIERARCHY.admin).toBeGreaterThan(ROLE_HIERARCHY.staff);
    expect(ROLE_HIERARCHY.staff).toBeGreaterThan(ROLE_HIERARCHY.member);
  });
});

describe("NAVIGATION_ITEMS", () => {
  it("member has Dashboard, Book Catalog, My Borrows, Profile", () => {
    const labels = NAVIGATION_ITEMS.member.map((item) => item.label);
    expect(labels).toContain("Dashboard");
    expect(labels).toContain("Book Catalog");
    expect(labels).toContain("My Borrows");
    expect(labels).toContain("Profile");
  });

  it("staff has Dashboard, Book Catalog, Book Management, Borrow Management, Member Management, Profile", () => {
    const labels = NAVIGATION_ITEMS.staff.map((item) => item.label);
    expect(labels).toContain("Dashboard");
    expect(labels).toContain("Book Catalog");
    expect(labels).toContain("Book Management");
    expect(labels).toContain("Borrow Management");
    expect(labels).toContain("Member Management");
    expect(labels).toContain("Profile");
  });

  it("admin has all staff routes plus User Registration", () => {
    const labels = NAVIGATION_ITEMS.admin.map((item) => item.label);
    expect(labels).toContain("Dashboard");
    expect(labels).toContain("Book Catalog");
    expect(labels).toContain("Book Management");
    expect(labels).toContain("Borrow Management");
    expect(labels).toContain("Member Management");
    expect(labels).toContain("User Registration");
    expect(labels).toContain("Profile");
  });
});

describe("canAccessRoute", () => {
  const allRoles: Role[] = ["member", "staff", "admin"];

  it("allows all roles to access /dashboard", () => {
    for (const role of allRoles) {
      expect(canAccessRoute(role, "/dashboard")).toBe(true);
    }
  });

  it("allows all roles to access /books", () => {
    for (const role of allRoles) {
      expect(canAccessRoute(role, "/books")).toBe(true);
    }
  });

  it("allows all roles to access /profile", () => {
    for (const role of allRoles) {
      expect(canAccessRoute(role, "/profile")).toBe(true);
    }
  });

  it("restricts /books/manage to staff and admin", () => {
    expect(canAccessRoute("member", "/books/manage")).toBe(false);
    expect(canAccessRoute("staff", "/books/manage")).toBe(true);
    expect(canAccessRoute("admin", "/books/manage")).toBe(true);
  });

  it("restricts /borrows to staff and admin", () => {
    expect(canAccessRoute("member", "/borrows")).toBe(false);
    expect(canAccessRoute("staff", "/borrows")).toBe(true);
    expect(canAccessRoute("admin", "/borrows")).toBe(true);
  });

  it("restricts /members to staff and admin", () => {
    expect(canAccessRoute("member", "/members")).toBe(false);
    expect(canAccessRoute("staff", "/members")).toBe(true);
    expect(canAccessRoute("admin", "/members")).toBe(true);
  });

  it("restricts /register to admin only", () => {
    expect(canAccessRoute("member", "/register")).toBe(false);
    expect(canAccessRoute("staff", "/register")).toBe(false);
    expect(canAccessRoute("admin", "/register")).toBe(true);
  });

  it("allows access to dynamic routes based on parent route permissions", () => {
    // /members/123 should follow /members permissions
    expect(canAccessRoute("member", "/members/123")).toBe(false);
    expect(canAccessRoute("staff", "/members/123")).toBe(true);
    expect(canAccessRoute("admin", "/members/123")).toBe(true);
  });

  it("allows access to unknown routes for any authenticated user", () => {
    expect(canAccessRoute("member", "/unknown-page")).toBe(true);
    expect(canAccessRoute("staff", "/unknown-page")).toBe(true);
    expect(canAccessRoute("admin", "/unknown-page")).toBe(true);
  });
});

describe("canPerformAction", () => {
  it("restricts create_book to staff and admin", () => {
    expect(canPerformAction("member", "create_book")).toBe(false);
    expect(canPerformAction("staff", "create_book")).toBe(true);
    expect(canPerformAction("admin", "create_book")).toBe(true);
  });

  it("restricts edit_book to staff and admin", () => {
    expect(canPerformAction("member", "edit_book")).toBe(false);
    expect(canPerformAction("staff", "edit_book")).toBe(true);
    expect(canPerformAction("admin", "edit_book")).toBe(true);
  });

  it("restricts delete_book to staff and admin", () => {
    expect(canPerformAction("member", "delete_book")).toBe(false);
    expect(canPerformAction("staff", "delete_book")).toBe(true);
    expect(canPerformAction("admin", "delete_book")).toBe(true);
  });

  it("restricts manage_members to staff and admin", () => {
    expect(canPerformAction("member", "manage_members")).toBe(false);
    expect(canPerformAction("staff", "manage_members")).toBe(true);
    expect(canPerformAction("admin", "manage_members")).toBe(true);
  });

  it("restricts register_users to admin only", () => {
    expect(canPerformAction("member", "register_users")).toBe(false);
    expect(canPerformAction("staff", "register_users")).toBe(false);
    expect(canPerformAction("admin", "register_users")).toBe(true);
  });

  it("allows borrow_book for all roles", () => {
    expect(canPerformAction("member", "borrow_book")).toBe(true);
    expect(canPerformAction("staff", "borrow_book")).toBe(true);
    expect(canPerformAction("admin", "borrow_book")).toBe(true);
  });

  it("allows return_book for all roles", () => {
    expect(canPerformAction("member", "return_book")).toBe(true);
    expect(canPerformAction("staff", "return_book")).toBe(true);
    expect(canPerformAction("admin", "return_book")).toBe(true);
  });

  it("denies unknown actions", () => {
    expect(canPerformAction("admin", "unknown_action")).toBe(false);
    expect(canPerformAction("member", "fly_to_moon")).toBe(false);
  });
});
