import { describe, it, expect } from 'vitest';
import { generateIdempotencyKey } from './idempotency';

const UUID_V4_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

describe('generateIdempotencyKey', () => {
  it('returns a valid UUID v4 string', () => {
    const key = generateIdempotencyKey();
    expect(key).toMatch(UUID_V4_REGEX);
  });

  it('returns a unique key on each call', () => {
    const key1 = generateIdempotencyKey();
    const key2 = generateIdempotencyKey();
    expect(key1).not.toBe(key2);
  });

  it('generates many unique keys without duplicates', () => {
    const keys = new Set<string>();
    for (let i = 0; i < 100; i++) {
      keys.add(generateIdempotencyKey());
    }
    expect(keys.size).toBe(100);
  });
});
