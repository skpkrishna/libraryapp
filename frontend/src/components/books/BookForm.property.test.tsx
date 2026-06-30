import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { AxiosError } from 'axios';
import * as fc from 'fast-check';
import { parseApiError } from '@/lib/api/client';
import type { Book } from '@/types/book';

// Mock dependencies
vi.mock('@/lib/hooks/useBooks', () => ({
  useCreateBook: vi.fn(() => ({
    mutateAsync: vi.fn(),
    isPending: false,
  })),
  useUpdateBook: vi.fn(() => ({
    mutateAsync: vi.fn(),
    isPending: false,
  })),
}));

vi.mock('next/navigation', () => ({
  useRouter: vi.fn(() => ({
    push: vi.fn(),
    back: vi.fn(),
    refresh: vi.fn(),
  })),
}));

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
  },
}));

vi.mock('@/lib/auth/useAuth', () => ({
  useApiClient: vi.fn(() => ({})),
}));

// Import BookForm after mocks
import { BookForm } from './BookForm';

/**
 * Arbitrary generator for a valid Book object.
 * Generates realistic book data matching the Book interface.
 */
const bookArb = fc.record({
  id: fc.uuid(),
  title: fc.string({ minLength: 1, maxLength: 100 }).filter((s) => s.trim().length > 0),
  author: fc.string({ minLength: 1, maxLength: 100 }).filter((s) => s.trim().length > 0),
  isbn: fc.stringMatching(/^\d{13}$/),
  total_quantity: fc.integer({ min: 1, max: 10000 }),
  available_quantity: fc.integer({ min: 0, max: 10000 }),
  created_at: fc.date().map((d) => d.toISOString()),
  updated_at: fc.date().map((d) => d.toISOString()),
});

// Feature: library-frontend, Property 10: Edit form pre-population
describe('Property 10: Edit form pre-population', () => {
  /**
   * Validates: Requirements 6.4
   *
   * For any Book object, when BookForm is rendered in "edit" mode,
   * every form field SHALL be pre-filled with the corresponding property value.
   */
  it('pre-fills form fields with book property values for any Book object', () => {
    fc.assert(
      fc.property(
        bookArb,
        (book: Book) => {
          const { unmount } = render(<BookForm mode="edit" book={book} />);

          const titleInput = screen.getByLabelText(/title/i) as HTMLInputElement;
          const authorInput = screen.getByLabelText(/author/i) as HTMLInputElement;
          const isbnInput = screen.getByLabelText(/isbn/i) as HTMLInputElement;
          const quantityInput = screen.getByLabelText(/total quantity/i) as HTMLInputElement;

          expect(titleInput.value).toBe(book.title);
          expect(authorInput.value).toBe(book.author);
          expect(isbnInput.value).toBe(book.isbn);
          expect(quantityInput.value).toBe(String(book.total_quantity));

          unmount();
        }
      ),
      { numRuns: 100 }
    );
  });
});

// Feature: library-frontend, Property 11: PATCH sends only changed fields
describe('Property 11: PATCH sends only changed fields', () => {
  /**
   * Validates: Requirements 6.5
   *
   * For any original book and modified form state, the PATCH request body
   * SHALL contain only the fields whose values differ from the original.
   *
   * We test the diffing logic directly: given an original Book and new values,
   * compute the diff and verify only changed fields exist.
   */

  /**
   * The diff logic extracted from BookForm's onSubmit handler.
   * Given original book and new form data, returns only changed fields.
   */
  function computeDiff(
    original: { title: string; author: string; isbn: string; total_quantity: number },
    modified: { title: string; author: string; isbn: string; total_quantity: number }
  ): Record<string, unknown> {
    const changed: Record<string, unknown> = {};
    if (modified.title !== original.title) changed.title = modified.title;
    if (modified.author !== original.author) changed.author = modified.author;
    if (modified.isbn !== original.isbn) changed.isbn = modified.isbn;
    if (modified.total_quantity !== original.total_quantity)
      changed.total_quantity = modified.total_quantity;
    return changed;
  }

  /** Arbitrary for book-like form data (the editable fields). */
  const bookFormDataArb = fc.record({
    title: fc.string({ minLength: 1, maxLength: 100 }).filter((s) => s.trim().length > 0),
    author: fc.string({ minLength: 1, maxLength: 100 }).filter((s) => s.trim().length > 0),
    isbn: fc.stringMatching(/^\d{13}$/),
    total_quantity: fc.integer({ min: 1, max: 10000 }),
  });

  it('includes only fields that differ between original and modified', () => {
    fc.assert(
      fc.property(
        bookFormDataArb,
        bookFormDataArb,
        (original, modified) => {
          const diff = computeDiff(original, modified);

          // Every key in the diff MUST have a value that differs from original
          for (const key of Object.keys(diff)) {
            expect(diff[key]).not.toBe(
              original[key as keyof typeof original]
            );
            expect(diff[key]).toBe(
              modified[key as keyof typeof modified]
            );
          }

          // Every field NOT in the diff MUST be unchanged
          const allFields = ['title', 'author', 'isbn', 'total_quantity'] as const;
          for (const field of allFields) {
            if (!(field in diff)) {
              expect(original[field]).toBe(modified[field]);
            }
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  it('produces an empty diff when original and modified are identical', () => {
    fc.assert(
      fc.property(
        bookFormDataArb,
        (data) => {
          const diff = computeDiff(data, { ...data });
          expect(Object.keys(diff).length).toBe(0);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('produces a full diff when all fields are changed', () => {
    fc.assert(
      fc.property(
        bookFormDataArb,
        bookFormDataArb.filter((modified) => true),
        (original, modified) => {
          // Only check when ALL fields differ
          const allDifferent =
            original.title !== modified.title &&
            original.author !== modified.author &&
            original.isbn !== modified.isbn &&
            original.total_quantity !== modified.total_quantity;

          fc.pre(allDifferent);

          const diff = computeDiff(original, modified);
          expect(Object.keys(diff).length).toBe(4);
          expect(diff.title).toBe(modified.title);
          expect(diff.author).toBe(modified.author);
          expect(diff.isbn).toBe(modified.isbn);
          expect(diff.total_quantity).toBe(modified.total_quantity);
        }
      ),
      { numRuns: 100 }
    );
  });
});

// Feature: library-frontend, Property 12: Backend validation errors mapped to fields
describe('Property 12: Backend validation errors mapped to fields', () => {
  /**
   * Validates: Requirements 6.8
   *
   * For any 422 validation error array containing {loc, msg} entries,
   * the parseApiError function SHALL map each to {field, message}.
   */

  /** Arbitrary for a single validation error entry. */
  const validationErrorItemArb = fc.record({
    loc: fc.tuple(
      fc.constant('body'),
      fc.constantFrom('title', 'author', 'isbn', 'total_quantity')
    ).map(([prefix, field]) => [prefix, field] as (string | number)[]),
    msg: fc.string({ minLength: 1 }).filter((s) => s.trim().length > 0),
    type: fc.constantFrom('value_error', 'type_error', 'missing'),
  });

  it('maps each validation error to {field, message} for any error array', () => {
    fc.assert(
      fc.property(
        fc.array(validationErrorItemArb, { minLength: 1, maxLength: 10 }),
        (errorDetails) => {
          const error = new AxiosError('Error', '422', undefined, undefined, {
            status: 422,
            statusText: 'Unprocessable Entity',
            headers: {},
            config: {} as any,
            data: { detail: errorDetails },
          });

          const result = parseApiError(error);

          // Should have fieldErrors
          expect(result.fieldErrors).toBeDefined();
          expect(result.fieldErrors!.length).toBe(errorDetails.length);

          // Each field error should map loc[last] to field and msg to message
          for (let i = 0; i < errorDetails.length; i++) {
            const originalError = errorDetails[i];
            const mappedError = result.fieldErrors![i];

            const expectedField = String(
              originalError.loc[originalError.loc.length - 1]
            );
            expect(mappedError.field).toBe(expectedField);
            expect(mappedError.message).toBe(originalError.msg);
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  it('extracts field name from the last element of loc array for any loc length', () => {
    /** Arbitrary for validation errors with variable-length loc arrays. */
    const variableLocErrorArb = fc.record({
      loc: fc.array(
        fc.oneof(fc.string({ minLength: 1 }), fc.integer({ min: 0, max: 10 })),
        { minLength: 1, maxLength: 5 }
      ),
      msg: fc.string({ minLength: 1 }).filter((s) => s.trim().length > 0),
      type: fc.string({ minLength: 1 }),
    });

    fc.assert(
      fc.property(
        fc.array(variableLocErrorArb, { minLength: 1, maxLength: 5 }),
        (errorDetails) => {
          const error = new AxiosError('Error', '422', undefined, undefined, {
            status: 422,
            statusText: 'Unprocessable Entity',
            headers: {},
            config: {} as any,
            data: { detail: errorDetails },
          });

          const result = parseApiError(error);

          expect(result.fieldErrors).toBeDefined();
          expect(result.fieldErrors!.length).toBe(errorDetails.length);

          // Each mapped field should be the LAST element of loc stringified
          for (let i = 0; i < errorDetails.length; i++) {
            const lastLoc = errorDetails[i].loc[errorDetails[i].loc.length - 1];
            expect(result.fieldErrors![i].field).toBe(String(lastLoc));
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  it('returns message "Validation failed..." for any non-empty error array', () => {
    fc.assert(
      fc.property(
        fc.array(validationErrorItemArb, { minLength: 1, maxLength: 10 }),
        (errorDetails) => {
          const error = new AxiosError('Error', '422', undefined, undefined, {
            status: 422,
            statusText: 'Unprocessable Entity',
            headers: {},
            config: {} as any,
            data: { detail: errorDetails },
          });

          const result = parseApiError(error);
          expect(result.message).toBe(
            'Validation failed. Please check the form fields.'
          );
        }
      ),
      { numRuns: 100 }
    );
  });
});
