import { describe, it, expect } from "vitest";
import { memberCreateSchema } from "./member";

describe("memberCreateSchema", () => {
  const validMember = {
    name: "Jane Smith",
    email: "jane@library.com",
  };

  it("accepts valid member input", () => {
    const result = memberCreateSchema.safeParse(validMember);
    expect(result.success).toBe(true);
  });

  it("accepts name at max length (100 chars)", () => {
    const result = memberCreateSchema.safeParse({
      ...validMember,
      name: "A".repeat(100),
    });
    expect(result.success).toBe(true);
  });

  it("rejects empty name", () => {
    const result = memberCreateSchema.safeParse({ ...validMember, name: "" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const nameError = result.error.issues.find((i) => i.path[0] === "name");
      expect(nameError?.message).toBe("Name is required");
    }
  });

  it("rejects name over 100 characters", () => {
    const result = memberCreateSchema.safeParse({ ...validMember, name: "A".repeat(101) });
    expect(result.success).toBe(false);
    if (!result.success) {
      const nameError = result.error.issues.find((i) => i.path[0] === "name");
      expect(nameError?.message).toBe("Name too long");
    }
  });

  it("rejects invalid email", () => {
    const result = memberCreateSchema.safeParse({ ...validMember, email: "not-valid" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const emailError = result.error.issues.find((i) => i.path[0] === "email");
      expect(emailError?.message).toBe("Invalid email address");
    }
  });

  it("rejects empty email", () => {
    const result = memberCreateSchema.safeParse({ ...validMember, email: "" });
    expect(result.success).toBe(false);
  });
});
