import { describe, it, expect } from "vitest";
import { loginSchema, registerSchema } from "./auth";

describe("loginSchema", () => {
  it("accepts valid login input", () => {
    const result = loginSchema.safeParse({
      email: "user@example.com",
      password: "password123",
    });
    expect(result.success).toBe(true);
  });

  it("rejects invalid email", () => {
    const result = loginSchema.safeParse({
      email: "not-an-email",
      password: "password123",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      const emailError = result.error.issues.find((i) => i.path[0] === "email");
      expect(emailError?.message).toBe("Invalid email address");
    }
  });

  it("rejects empty email", () => {
    const result = loginSchema.safeParse({
      email: "",
      password: "password123",
    });
    expect(result.success).toBe(false);
  });

  it("rejects empty password", () => {
    const result = loginSchema.safeParse({
      email: "user@example.com",
      password: "",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      const pwError = result.error.issues.find((i) => i.path[0] === "password");
      expect(pwError?.message).toBe("Password is required");
    }
  });
});

describe("registerSchema", () => {
  const validRegister = {
    email: "admin@library.com",
    password: "securepass123",
    name: "John Doe",
    role: "admin" as const,
  };

  it("accepts valid register input", () => {
    const result = registerSchema.safeParse(validRegister);
    expect(result.success).toBe(true);
  });

  it("accepts all valid roles", () => {
    for (const role of ["admin", "staff", "member"]) {
      const result = registerSchema.safeParse({ ...validRegister, role });
      expect(result.success).toBe(true);
    }
  });

  it("rejects invalid email", () => {
    const result = registerSchema.safeParse({ ...validRegister, email: "bad-email" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const emailError = result.error.issues.find((i) => i.path[0] === "email");
      expect(emailError?.message).toBe("Invalid email address");
    }
  });

  it("rejects password shorter than 8 characters", () => {
    const result = registerSchema.safeParse({ ...validRegister, password: "short" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const pwError = result.error.issues.find((i) => i.path[0] === "password");
      expect(pwError?.message).toBe("Password must be at least 8 characters");
    }
  });

  it("accepts password of exactly 8 characters", () => {
    const result = registerSchema.safeParse({ ...validRegister, password: "12345678" });
    expect(result.success).toBe(true);
  });

  it("rejects empty name", () => {
    const result = registerSchema.safeParse({ ...validRegister, name: "" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const nameError = result.error.issues.find((i) => i.path[0] === "name");
      expect(nameError?.message).toBe("Name is required");
    }
  });

  it("rejects name over 100 characters", () => {
    const result = registerSchema.safeParse({ ...validRegister, name: "A".repeat(101) });
    expect(result.success).toBe(false);
    if (!result.success) {
      const nameError = result.error.issues.find((i) => i.path[0] === "name");
      expect(nameError?.message).toBe("Name too long");
    }
  });

  it("rejects invalid role", () => {
    const result = registerSchema.safeParse({ ...validRegister, role: "superuser" });
    expect(result.success).toBe(false);
  });
});
