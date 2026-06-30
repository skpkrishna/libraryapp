// Feature: library-frontend, Property 13: Idempotency key uniqueness
import { describe, it, expect } from 'vitest';
import * as fc from 'fast-check';
import { generateIdempotencyKey } from '@/lib/utils/idempotency';

const UUID_V4_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

describe('Property 13: Idempotency key uniqueness', () => {
  // **Validates: Requirements 12.2**
  it('every generated key is a valid UUID v4 and all keys in a sequence are unique', () => {
    fc.assert(
      fc.property(
        fc.nat({ max: 48 }).map(n => n + 2),
        (sequenceLength) => {
          const keys: string[] = [];

          for (let i = 0; i < sequenceLength; i++) {
            keys.push(generateIdempotencyKey());
          }

          // All keys must be valid UUID v4
          for (const key of keys) {
            expect(key).toMatch(UUID_V4_REGEX);
          }

          // All keys must be unique
          const uniqueKeys = new Set(keys);
          expect(uniqueKeys.size).toBe(keys.length);
        }
      ),
      { numRuns: 100 }
    );
  });
});
