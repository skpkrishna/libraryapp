// Feature: library-frontend, Property 8: Data display completeness (Book in catalog and detail)
import { describe, it, expect, vi, beforeEach } from "vitest";
import * as fc from "fast-check";
import { render, screen } from "@testing-library/react";
import React from "react";

// Use vi.hoisted to define mocks that can be referenced in vi.mock factories
const { mockPush } = vi.hoisted(() => {
  const mockPush = vi.fn();
  return { mockPush };
});

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: vi.fn() }),
}));

import { BookCard } from "./BookCard";
import type { Book } from "@/types/book";

/**
 * Property 8: Data display completeness (Book in catalog and detail)
 *
 * *For any* Book object, when rendered by BookCard, the rendered output SHALL contain:
 * title, author, ISBN, available_quantity.
 *
 * **Validates: Requirements 4.2, 5.1**
 */
describe("Property 8: Data display completeness (Book in catalog)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Book arbitrary generator
  const bookArbitrary = fc.record({
    id: fc.uuid(),
    title: fc.string({ minLength: 1, maxLength: 100 }),
    author: fc.string({ minLength: 1, maxLength: 100 }),
    isbn: fc.stringMatching(/^\d{13}$/),
    total_quantity: fc.integer({ min: 0, max: 1000 }),
    available_quantity: fc.integer({ min: 0, max: 1000 }),
    created_at: fc.constant("2024-01-01T00:00:00Z"),
    updated_at: fc.constant("2024-01-01T00:00:00Z"),
  });

  it("BookCard renders title, author, ISBN, and available_quantity for any generated Book", () => {
    fc.assert(
      fc.property(bookArbitrary, (book: Book) => {
        const { container, unmount } = render(<BookCard book={book} />);

        const renderedText = container.textContent || "";

        // Title must be present
        expect(renderedText).toContain(book.title);

        // Author must be present
        expect(renderedText).toContain(book.author);

        // ISBN must be present
        expect(renderedText).toContain(book.isbn);

        // Available quantity must be present
        expect(renderedText).toContain(String(book.available_quantity));

        // Clean up to avoid memory leaks across iterations
        unmount();
      }),
      { numRuns: 100 }
    );
  });
});
