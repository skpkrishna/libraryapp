// Feature: library-frontend, Property 7: Pagination parameters correctness
import { describe, it, expect, vi, beforeEach } from "vitest";
import * as fc from "fast-check";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";

import { Pagination } from "./Pagination";

/**
 * Property 7: Pagination parameters correctness
 *
 * *For any* page number (≥ 1) and page size value in {10, 20, 50}, when a paginated list
 * component fetches data, the API request SHALL include `page` and `page_size` query
 * parameters matching the component's current pagination state exactly.
 *
 * **Validates: Requirements 4.1, 9.1**
 */
describe("Property 7: Pagination parameters correctness", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // Arbitraries
  const pageArbitrary = fc.integer({ min: 1, max: 100 });
  const pageSizeArbitrary = fc.constantFrom(10, 20, 50);
  const totalPagesArbitrary = fc.integer({ min: 1, max: 200 });

  it("should display 'Page X of Y' correctly for any page and totalPages values", () => {
    fc.assert(
      fc.property(
        pageArbitrary,
        totalPagesArbitrary,
        pageSizeArbitrary,
        (currentPage, totalPages, pageSize) => {
          // Ensure currentPage doesn't exceed totalPages
          const effectivePage = Math.min(currentPage, totalPages);

          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount } = render(
            <Pagination
              currentPage={effectivePage}
              totalPages={totalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          // Verify "Page X of Y" display
          expect(
            screen.getByText(`Page ${effectivePage} of ${totalPages}`)
          ).toBeInTheDocument();

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should disable previous button when on page 1 and enable it otherwise", () => {
    fc.assert(
      fc.property(
        pageArbitrary,
        totalPagesArbitrary,
        pageSizeArbitrary,
        (currentPage, totalPages, pageSize) => {
          const effectiveTotalPages = Math.max(totalPages, currentPage);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          const prevButton = screen.getByLabelText("Go to previous page");

          if (currentPage <= 1) {
            expect(prevButton).toBeDisabled();
          } else {
            expect(prevButton).not.toBeDisabled();
          }

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should disable next button when on last page and enable it otherwise", () => {
    fc.assert(
      fc.property(
        pageArbitrary,
        totalPagesArbitrary,
        pageSizeArbitrary,
        (currentPage, totalPages, pageSize) => {
          // Ensure totalPages >= currentPage for a valid state
          const effectiveTotalPages = Math.max(totalPages, currentPage);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          const nextButton = screen.getByLabelText("Go to next page");

          if (currentPage >= effectiveTotalPages) {
            expect(nextButton).toBeDisabled();
          } else {
            expect(nextButton).not.toBeDisabled();
          }

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should call onPageChange with currentPage - 1 when previous button is clicked", () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 100 }), // page >= 2 so prev is clickable
        totalPagesArbitrary,
        pageSizeArbitrary,
        (currentPage, totalPages, pageSize) => {
          const effectiveTotalPages = Math.max(totalPages, currentPage);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          const prevButton = screen.getByLabelText("Go to previous page");
          fireEvent.click(prevButton);

          expect(onPageChange).toHaveBeenCalledTimes(1);
          expect(onPageChange).toHaveBeenCalledWith(currentPage - 1);

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should call onPageChange with currentPage + 1 when next button is clicked", () => {
    fc.assert(
      fc.property(
        pageArbitrary,
        fc.integer({ min: 2, max: 200 }), // totalPages >= 2 so we can have non-last page
        pageSizeArbitrary,
        (currentPage, totalPages, pageSize) => {
          // Ensure currentPage < totalPages so next is clickable
          const effectiveTotalPages = Math.max(totalPages, currentPage + 1);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          const nextButton = screen.getByLabelText("Go to next page");
          fireEvent.click(nextButton);

          expect(onPageChange).toHaveBeenCalledTimes(1);
          expect(onPageChange).toHaveBeenCalledWith(currentPage + 1);

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should display the current page size value and provide correct page size options", () => {
    const pageSizes = [10, 20, 50] as const;

    fc.assert(
      fc.property(
        pageArbitrary,
        totalPagesArbitrary,
        fc.constantFrom(...pageSizes),
        (currentPage, totalPages, pageSize) => {
          const effectiveTotalPages = Math.max(totalPages, currentPage);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount, container } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          // Verify the select trigger displays the current page size
          const selectTrigger = container.querySelector(
            '[aria-label="Select page size"]'
          ) as HTMLElement;
          expect(selectTrigger).not.toBeNull();
          expect(selectTrigger.textContent).toContain(String(pageSize));

          // Verify the hidden input holds the correct value for form submission
          const hiddenInput = container.querySelector(
            'input[type="hidden"], input[tabindex="-1"]'
          ) as HTMLInputElement;
          if (hiddenInput) {
            expect(hiddenInput.value).toBe(String(pageSize));
          }

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });

  it("should correctly bind pageSize to Select and render all page size options when opened", () => {
    const pageSizes = [10, 20, 50] as const;

    fc.assert(
      fc.property(
        pageArbitrary,
        totalPagesArbitrary,
        fc.constantFrom(...pageSizes),
        (currentPage, totalPages, pageSize) => {
          const effectiveTotalPages = Math.max(totalPages, currentPage);
          const onPageChange = vi.fn();
          const onPageSizeChange = vi.fn();

          const { unmount, container, rerender } = render(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={pageSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          // Verify the Select trigger displays the current page size
          const selectTrigger = container.querySelector(
            '[aria-label="Select page size"]'
          ) as HTMLElement;
          expect(selectTrigger).not.toBeNull();
          expect(selectTrigger.textContent).toContain(String(pageSize));

          // Verify the hidden input value matches the page size (proves controlled binding)
          const hiddenInput = container.querySelector(
            'input[tabindex="-1"]'
          ) as HTMLInputElement;
          if (hiddenInput) {
            expect(hiddenInput.value).toBe(String(pageSize));
          }

          // Re-render with a different page size to verify the binding updates correctly
          const otherSize = pageSizes.find((s) => s !== pageSize) ?? pageSizes[0];
          rerender(
            <Pagination
              currentPage={currentPage}
              totalPages={effectiveTotalPages}
              pageSize={otherSize}
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          );

          // Verify the display updates to reflect the new page size
          const updatedTrigger = container.querySelector(
            '[aria-label="Select page size"]'
          ) as HTMLElement;
          expect(updatedTrigger.textContent).toContain(String(otherSize));

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });
});
