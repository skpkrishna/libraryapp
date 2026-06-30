import { v4 as uuidv4 } from 'uuid';

/**
 * Generates a unique UUID v4 string for use as an X-Idempotency-Key header
 * on state-changing requests (POST, PATCH, DELETE).
 */
export function generateIdempotencyKey(): string {
  return uuidv4();
}
