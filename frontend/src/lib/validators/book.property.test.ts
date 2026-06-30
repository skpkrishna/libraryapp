// Feature: library-frontend, Property 9: Book form validation schema
import { describe, it, expect } from 'vitest';
import * as fc from 'fast-check';
import { bookCreateSchema } from '@/lib/validators/book';

/**
 * Property 9: Book form validation schema
 *
 * *For any* input object, the book creation Zod schema SHALL accept it if and only if:
 * - title is a non-empty string ≤ 500 chars
 * - author is a non-empty string ≤ 200 chars
 * - isbn is exactly 13 digit characters
 * - total_quantity is an integer between 1 and 10000 inclusive
 *
 * **Validates: Requirements 6.2, 14.4**
 */
describe('Property 9: Book form validation schema', () => {
  // Generator for valid book inputs
  const validBookArbitrary = fc.record({
    title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
    author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
    isbn: fc.stringMatching(/^\d{13}$/),
    total_quantity: fc.integer({ min: 1, max: 10000 }),
  });

  it('should accept all valid book inputs', () => {
    fc.assert(
      fc.property(validBookArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(true);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with invalid title (empty string)', () => {
    const invalidTitleArbitrary = fc.record({
      title: fc.constant(''),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc.stringMatching(/^\d{13}$/),
      total_quantity: fc.integer({ min: 1, max: 10000 }),
    });

    fc.assert(
      fc.property(invalidTitleArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with title too long (> 500 chars)', () => {
    const longTitleArbitrary = fc.record({
      title: fc.string({ minLength: 501, maxLength: 600 }),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc.stringMatching(/^\d{13}$/),
      total_quantity: fc.integer({ min: 1, max: 10000 }),
    });

    fc.assert(
      fc.property(longTitleArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with invalid isbn (wrong length)', () => {
    const wrongLengthIsbnArbitrary = fc.record({
      title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc
        .integer({ min: 1, max: 20 })
        .filter((len) => len !== 13)
        .chain((len) => fc.stringMatching(new RegExp(`^\\d{${len}}$`))),
      total_quantity: fc.integer({ min: 1, max: 10000 }),
    });

    fc.assert(
      fc.property(wrongLengthIsbnArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with invalid isbn (non-digit characters)', () => {
    // Generate 13-char strings that contain at least one non-digit
    const nonDigitIsbnArbitrary = fc.record({
      title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc
        .string({ minLength: 13, maxLength: 13 })
        .filter((s) => s.length === 13 && !/^\d{13}$/.test(s)),
      total_quantity: fc.integer({ min: 1, max: 10000 }),
    });

    fc.assert(
      fc.property(nonDigitIsbnArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with invalid quantity (0)', () => {
    const zeroQuantityArbitrary = fc.record({
      title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc.stringMatching(/^\d{13}$/),
      total_quantity: fc.constant(0),
    });

    fc.assert(
      fc.property(zeroQuantityArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with invalid quantity (> 10000)', () => {
    const overMaxQuantityArbitrary = fc.record({
      title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc.stringMatching(/^\d{13}$/),
      total_quantity: fc.integer({ min: 10001, max: 100000 }),
    });

    fc.assert(
      fc.property(overMaxQuantityArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should reject inputs with non-integer quantity', () => {
    const nonIntegerQuantityArbitrary = fc.record({
      title: fc.string({ minLength: 1, maxLength: 500 }).filter((s) => s.trim().length > 0),
      author: fc.string({ minLength: 1, maxLength: 200 }).filter((s) => s.trim().length > 0),
      isbn: fc.stringMatching(/^\d{13}$/),
      total_quantity: fc
        .double({ min: 1, max: 10000, noNaN: true })
        .filter((n) => !Number.isInteger(n)),
    });

    fc.assert(
      fc.property(nonIntegerQuantityArbitrary, (input) => {
        const result = bookCreateSchema.safeParse(input);
        expect(result.success).toBe(false);
      }),
      { numRuns: 100 }
    );
  });

  it('should never throw an error on arbitrary input (robustness)', () => {
    const arbitraryInput = fc.anything();

    fc.assert(
      fc.property(arbitraryInput, (input) => {
        const result = bookCreateSchema.safeParse(input);
        // safeParse should never throw - it always returns a result object
        expect(result).toHaveProperty('success');
        expect(typeof result.success).toBe('boolean');
      }),
      { numRuns: 100 }
    );
  });
});
