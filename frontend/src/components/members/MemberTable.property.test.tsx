// Feature: library-frontend, Property 8: Data display completeness (Member entry)
import { describe, it, expect, vi } from "vitest";
import * as fc from "fast-check";
import { render } from "@testing-library/react";
import React from "react";

import { MemberTable } from "./MemberTable";
import { formatCurrency } from "@/lib/utils/format";
import type { MemberListItem } from "./MemberTable";

// Mock next/navigation
const mockPush = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: vi.fn() }),
}));

// Arbitrary generator for MemberListItem objects
const memberArbitrary = fc.record({
  id: fc.uuid(),
  name: fc.string({ minLength: 1, maxLength: 50 }),
  email: fc.emailAddress(),
  active_borrows_count: fc.integer({ min: 0, max: 20 }),
  outstanding_fines: fc.double({ min: 0, max: 500, noNaN: true }),
  created_at: fc.constant("2024-01-01T00:00:00Z"),
  updated_at: fc.constant("2024-01-01T00:00:00Z"),
});

/**
 * Property 8: Data display completeness (Member entry)
 *
 * *For any* Member object with active_borrows_count and outstanding_fines,
 * when rendered by MemberTable, the rendered row SHALL contain:
 * name, email, active_borrows_count, and outstanding_fines (formatted as currency).
 *
 * **Validates: Requirements 9.2**
 */
describe("Property 8: Data display completeness (Member entry)", () => {
  it("should render member name for any generated Member", () => {
    fc.assert(
      fc.property(memberArbitrary, (member: MemberListItem) => {
        const { container } = render(
          <MemberTable
            members={[member]}
            totalCount={1}
            page={1}
            pageSize={20}
            isLoading={false}
            onPageChange={vi.fn()}
            onPageSizeChange={vi.fn()}
          />
        );

        const text = container.textContent ?? "";
        expect(text).toContain(member.name);
      }),
      { numRuns: 100 }
    );
  });

  it("should render member email for any generated Member", () => {
    fc.assert(
      fc.property(memberArbitrary, (member: MemberListItem) => {
        const { container } = render(
          <MemberTable
            members={[member]}
            totalCount={1}
            page={1}
            pageSize={20}
            isLoading={false}
            onPageChange={vi.fn()}
            onPageSizeChange={vi.fn()}
          />
        );

        const text = container.textContent ?? "";
        expect(text).toContain(member.email);
      }),
      { numRuns: 100 }
    );
  });

  it("should render active_borrows_count for any generated Member", () => {
    fc.assert(
      fc.property(memberArbitrary, (member: MemberListItem) => {
        const { container } = render(
          <MemberTable
            members={[member]}
            totalCount={1}
            page={1}
            pageSize={20}
            isLoading={false}
            onPageChange={vi.fn()}
            onPageSizeChange={vi.fn()}
          />
        );

        const text = container.textContent ?? "";
        expect(text).toContain(String(member.active_borrows_count));
      }),
      { numRuns: 100 }
    );
  });

  it("should render outstanding_fines formatted as currency for any generated Member", () => {
    fc.assert(
      fc.property(memberArbitrary, (member: MemberListItem) => {
        const { container } = render(
          <MemberTable
            members={[member]}
            totalCount={1}
            page={1}
            pageSize={20}
            isLoading={false}
            onPageChange={vi.fn()}
            onPageSizeChange={vi.fn()}
          />
        );

        const text = container.textContent ?? "";
        expect(text).toContain(formatCurrency(member.outstanding_fines!));
      }),
      { numRuns: 100 }
    );
  });
});
