import { describe, it, expect } from "vitest";
import { bookCreateSchema } from "./book";

describe("bookCreateSchema", () => {
  const validBook = {
    title: "The Great Gatsby",
    author: "F. Scott Fitzgerald",
    isbn: "9780743273565",
    total_quantity: 5,
  };

  it("accepts valid book input", () => {
    const result = bookCreateSchema.safeParse(validBook);
    expect(result.success).toBe(true);
  });

  it("accepts boundary values (min)", () => {
    const result = bookCreateSchema.safeParse({
      title: "A",
      author: "B",
      isbn: "1234567890123",
      total_quantity: 1,
    });
    expect(result.success).toBe(true);
  });

  it("accepts boundary values (max)", () => {
    const result = bookCreateSchema.safeParse({
      title: "A".repeat(500),
      author: "B".repeat(200),
      isbn: "9".repeat(13),
      total_quantity: 10000,
    });
    expect(result.success).toBe(true);
  });

  it("rejects empty title", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, title: "" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const titleError = result.error.issues.find((i) => i.path[0] === "title");
      expect(titleError?.message).toBe("Title is required");
    }
  });

  it("rejects title over 500 characters", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, title: "A".repeat(501) });
    expect(result.success).toBe(false);
    if (!result.success) {
      const titleError = result.error.issues.find((i) => i.path[0] === "title");
      expect(titleError?.message).toBe("Title too long");
    }
  });

  it("rejects empty author", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, author: "" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const authorError = result.error.issues.find((i) => i.path[0] === "author");
      expect(authorError?.message).toBe("Author is required");
    }
  });

  it("rejects author over 200 characters", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, author: "B".repeat(201) });
    expect(result.success).toBe(false);
    if (!result.success) {
      const authorError = result.error.issues.find((i) => i.path[0] === "author");
      expect(authorError?.message).toBe("Author name too long");
    }
  });

  it("rejects ISBN shorter than 13 digits", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, isbn: "123456789012" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const isbnError = result.error.issues.find((i) => i.path[0] === "isbn");
      expect(isbnError?.message).toBe("ISBN must be 13 digits");
    }
  });

  it("rejects ISBN longer than 13 digits", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, isbn: "12345678901234" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const isbnError = result.error.issues.find((i) => i.path[0] === "isbn");
      expect(isbnError?.message).toBe("ISBN must be 13 digits");
    }
  });

  it("rejects ISBN with non-digit characters", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, isbn: "978074327356X" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const isbnError = result.error.issues.find((i) => i.path[0] === "isbn");
      expect(isbnError?.message).toBe("ISBN must contain only digits");
    }
  });

  it("rejects total_quantity of 0", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, total_quantity: 0 });
    expect(result.success).toBe(false);
    if (!result.success) {
      const qtyError = result.error.issues.find((i) => i.path[0] === "total_quantity");
      expect(qtyError?.message).toBe("Minimum 1");
    }
  });

  it("rejects total_quantity over 10000", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, total_quantity: 10001 });
    expect(result.success).toBe(false);
    if (!result.success) {
      const qtyError = result.error.issues.find((i) => i.path[0] === "total_quantity");
      expect(qtyError?.message).toBe("Maximum 10,000");
    }
  });

  it("rejects non-integer total_quantity", () => {
    const result = bookCreateSchema.safeParse({ ...validBook, total_quantity: 5.5 });
    expect(result.success).toBe(false);
  });
});
