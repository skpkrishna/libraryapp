// Feature: library-frontend, Property 17: Button disabled during pending action
import { describe, it, expect, vi, beforeEach } from "vitest";
import * as fc from "fast-check";
import { render } from "@testing-library/react";
import React from "react";

// Use vi.hoisted to define mock state that can be referenced in vi.mock factories
const { mockMutate, mockIsPending } = vi.hoisted(() => {
  const mockMutate = vi.fn();
  const mockIsPending = { value: true };
  return { mockMutate, mockIsPending };
});

// Mock useBorrows hooks
vi.mock("@/lib/hooks/useBorrows", () => ({
  useCreateBorrow: () => ({ mutate: mockMutate, isPending: mockIsPending.value }),
  useReturnBorrow: () => ({ mutate: mockMutate, isPending: mockIsPending.value }),
}));

import { BorrowButton } from "./BorrowButton";
import { ReturnButton } from "./ReturnButton";

/**
 * Property 17: Button disabled during pending action
 *
 * *For any* action button that triggers an API request, the button SHALL be disabled
 * from the moment the request is initiated until the response is received.
 *
 * **Validates: Requirements 14.2**
 */
describe("Property 17: Button disabled during pending action", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Generator for random UUID-like IDs
  const idArbitrary = fc.uuid();

  describe("BorrowButton disabled when mutation is pending", () => {
    it("for any bookId, BorrowButton is disabled when isPending is true", () => {
      mockIsPending.value = true;

      fc.assert(
        fc.property(idArbitrary, (bookId: string) => {
          const { container, unmount } = render(<BorrowButton bookId={bookId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(true);

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any bookId, BorrowButton shows 'Borrowing...' text when pending", () => {
      mockIsPending.value = true;

      fc.assert(
        fc.property(idArbitrary, (bookId: string) => {
          const { container, unmount } = render(<BorrowButton bookId={bookId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.textContent).toBe("Borrowing...");

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any bookId, BorrowButton is enabled when isPending is false and not externally disabled", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (bookId: string) => {
          const { container, unmount } = render(<BorrowButton bookId={bookId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(false);
          expect(button!.textContent).toBe("Borrow");

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any bookId, BorrowButton is disabled when disabled prop is true regardless of pending state", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (bookId: string) => {
          const { container, unmount } = render(
            <BorrowButton bookId={bookId} disabled={true} />
          );

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(true);

          unmount();
        }),
        { numRuns: 100 }
      );
    });
  });

  describe("ReturnButton disabled when mutation is pending", () => {
    it("for any borrowId, ReturnButton is disabled when isPending is true", () => {
      mockIsPending.value = true;

      fc.assert(
        fc.property(idArbitrary, (borrowId: string) => {
          const { container, unmount } = render(<ReturnButton borrowId={borrowId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(true);

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any borrowId, ReturnButton shows 'Returning...' text when pending", () => {
      mockIsPending.value = true;

      fc.assert(
        fc.property(idArbitrary, (borrowId: string) => {
          const { container, unmount } = render(<ReturnButton borrowId={borrowId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.textContent).toBe("Returning...");

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any borrowId, ReturnButton is enabled when isPending is false and not externally disabled", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (borrowId: string) => {
          const { container, unmount } = render(<ReturnButton borrowId={borrowId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(false);
          expect(button!.textContent).toBe("Return");

          unmount();
        }),
        { numRuns: 100 }
      );
    });

    it("for any borrowId, ReturnButton is disabled when disabled prop is true regardless of pending state", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (borrowId: string) => {
          const { container, unmount } = render(
            <ReturnButton borrowId={borrowId} disabled={true} />
          );

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.disabled).toBe(true);

          unmount();
        }),
        { numRuns: 100 }
      );
    });
  });

  describe("BorrowButton aria-label consistency", () => {
    it("for any bookId, BorrowButton renders with correct aria-label", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (bookId: string) => {
          const { container, unmount } = render(<BorrowButton bookId={bookId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.getAttribute("aria-label")).toBe("Borrow this book");

          unmount();
        }),
        { numRuns: 100 }
      );
    });
  });

  describe("ReturnButton aria-label consistency", () => {
    it("for any borrowId, ReturnButton renders with correct aria-label", () => {
      mockIsPending.value = false;

      fc.assert(
        fc.property(idArbitrary, (borrowId: string) => {
          const { container, unmount } = render(<ReturnButton borrowId={borrowId} />);

          const button = container.querySelector("button");
          expect(button).not.toBeNull();
          expect(button!.getAttribute("aria-label")).toBe("Return this book");

          unmount();
        }),
        { numRuns: 100 }
      );
    });
  });
});
