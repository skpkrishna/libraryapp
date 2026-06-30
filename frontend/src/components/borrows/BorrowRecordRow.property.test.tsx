// Feature: library-frontend, Property 8: Data display completeness (Borrow record)
import { describe, it, expect } from "vitest";
import * as fc from "fast-check";
import { render } from "@testing-library/react";
import React from "react";

import { BorrowRecordRow } from "./BorrowRecordRow";
import { formatDate, formatCurrency } from "@/lib/utils/format";
import type { BorrowRecord, BorrowStatus } from "@/types/borrow";

// Arbitrary generator for BorrowRecord objects
const borrowRecordArbitrary = fc.record({
  id: fc.uuid(),
  book_id: fc.uuid(),
  member_id: fc.uuid(),
  borrow_date: fc.constant("2024-01-15T00:00:00Z"),
  due_date: fc.constant("2024-02-15T00:00:00Z"),
  return_date: fc.oneof(fc.constant(null), fc.constant("2024-02-10T00:00:00Z")),
  fine_amount: fc.double({ min: 0, max: 100, noNaN: true }),
  status: fc.constantFrom<BorrowStatus>("active", "returned", "overdue"),
  created_at: fc.constant("2024-01-15T00:00:00Z"),
  updated_at: fc.constant("2024-01-15T00:00:00Z"),
});

// Status label mapping matching the component's statusConfig
const statusLabels: Record<BorrowStatus, string> = {
  active: "Active",
  returned: "Returned",
  overdue: "Overdue",
};

/**
 * Property 8: Data display completeness (Borrow record)
 *
 * *For any* BorrowRecord object, when rendered by BorrowRecordRow, the rendered output
 * SHALL contain: book_id, member_id, borrow_date, due_date, return_date (or "—" if null),
 * status label, and fine_amount formatted as currency.
 *
 * **Validates: Requirements 11.2**
 */
describe("Property 8: Data display completeness (Borrow record)", () => {
  it("should render book_id and member_id for any BorrowRecord", () => {
    fc.assert(
      fc.property(borrowRecordArbitrary, (record: BorrowRecord) => {
        const { container } = render(
          <table>
            <tbody>
              <BorrowRecordRow record={record} />
            </tbody>
          </table>
        );

        const text = container.textContent ?? "";

        // book_id and member_id are rendered directly as UUIDs
        expect(text).toContain(record.book_id);
        expect(text).toContain(record.member_id);
      }),
      { numRuns: 100 }
    );
  });

  it("should render formatted borrow_date and due_date for any BorrowRecord", () => {
    fc.assert(
      fc.property(borrowRecordArbitrary, (record: BorrowRecord) => {
        const { container } = render(
          <table>
            <tbody>
              <BorrowRecordRow record={record} />
            </tbody>
          </table>
        );

        const text = container.textContent ?? "";

        // Dates are formatted via formatDate
        expect(text).toContain(formatDate(record.borrow_date));
        expect(text).toContain(formatDate(record.due_date));
      }),
      { numRuns: 100 }
    );
  });

  it("should render return_date or dash when null for any BorrowRecord", () => {
    fc.assert(
      fc.property(borrowRecordArbitrary, (record: BorrowRecord) => {
        const { container } = render(
          <table>
            <tbody>
              <BorrowRecordRow record={record} />
            </tbody>
          </table>
        );

        const text = container.textContent ?? "";

        if (record.return_date === null) {
          // When return_date is null, show "—"
          expect(text).toContain("—");
        } else {
          // When return_date is present, show formatted date
          expect(text).toContain(formatDate(record.return_date));
        }
      }),
      { numRuns: 100 }
    );
  });

  it("should render the correct status label for any BorrowRecord", () => {
    fc.assert(
      fc.property(borrowRecordArbitrary, (record: BorrowRecord) => {
        const { container } = render(
          <table>
            <tbody>
              <BorrowRecordRow record={record} />
            </tbody>
          </table>
        );

        const text = container.textContent ?? "";

        // Status is rendered as its human-readable label
        expect(text).toContain(statusLabels[record.status]);
      }),
      { numRuns: 100 }
    );
  });

  it("should render formatted fine_amount for any BorrowRecord", () => {
    fc.assert(
      fc.property(borrowRecordArbitrary, (record: BorrowRecord) => {
        const { container } = render(
          <table>
            <tbody>
              <BorrowRecordRow record={record} />
            </tbody>
          </table>
        );

        const text = container.textContent ?? "";

        // fine_amount is rendered via formatCurrency
        expect(text).toContain(formatCurrency(record.fine_amount));
      }),
      { numRuns: 100 }
    );
  });
});
