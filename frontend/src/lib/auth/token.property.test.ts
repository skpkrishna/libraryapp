// Feature: library-frontend, Property 2: Token refresh timing threshold
// Feature: library-frontend, Property 3: 401 response triggers session cleanup
// Feature: library-frontend, Property 4: JWT role extraction round-trip
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import * as fc from 'fast-check';
import { decodeToken, shouldRefreshToken } from '@/lib/auth/token';
import { createApiClient } from '@/lib/api/client';

/**
 * Helper: Creates a fake JWT with the given payload.
 * jwt-decode only parses the base64url-encoded payload segment,
 * so we can create testable tokens without real signing.
 */
function createFakeJwt(payload: Record<string, unknown>): string {
  const header = { alg: 'HS256', typ: 'JWT' };
  const encode = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj)).toString('base64url');
  return `${encode(header)}.${encode(payload as Record<string, unknown>)}.fake-signature`;
}

/**
 * Property 2: Token refresh timing threshold
 *
 * *For any* JWT token with an `exp` claim, the auth module SHALL trigger a refresh
 * request if and only if the token's remaining time-to-live is less than or equal
 * to 300 seconds (5 minutes). Tokens with more than 300 seconds remaining SHALL NOT
 * trigger a refresh.
 *
 * **Validates: Requirements 1.6**
 */
describe('Property 2: Token refresh timing threshold', () => {
  const FIXED_NOW = 1700000000; // Fixed timestamp in seconds

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(FIXED_NOW * 1000); // setSystemTime takes milliseconds
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('should return true when remaining time is ≤ 300 seconds', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 0, max: 300 }), // remaining seconds: 0 to 300
        (remaining) => {
          const exp = FIXED_NOW + remaining;
          const token = createFakeJwt({
            user_id: 'user-1',
            role: 'member',
            exp,
            iat: FIXED_NOW - 3600,
          });
          expect(shouldRefreshToken(token)).toBe(true);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('should return false when remaining time is > 300 seconds', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 301, max: 86400 }), // remaining seconds: 301 to 1 day
        (remaining) => {
          const exp = FIXED_NOW + remaining;
          const token = createFakeJwt({
            user_id: 'user-1',
            role: 'member',
            exp,
            iat: FIXED_NOW - 3600,
          });
          expect(shouldRefreshToken(token)).toBe(false);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('should correctly classify any exp timestamp relative to now', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: -3600, max: 86400 }), // offset from now: -1hr to +1day
        (offset) => {
          const exp = FIXED_NOW + offset;
          const remaining = exp - FIXED_NOW;
          const token = createFakeJwt({
            user_id: 'user-1',
            role: 'staff',
            exp,
            iat: FIXED_NOW - 7200,
          });
          const result = shouldRefreshToken(token);
          if (remaining <= 300) {
            expect(result).toBe(true);
          } else {
            expect(result).toBe(false);
          }
        }
      ),
      { numRuns: 100 }
    );
  });
});

/**
 * Property 3: 401 response triggers session cleanup
 *
 * *For any* API response with HTTP status 401, regardless of the endpoint path
 * or request method, the auth module SHALL clear the stored token and initiate
 * a redirect to the login page (via onUnauthorized callback).
 *
 * **Validates: Requirements 1.10**
 */
describe('Property 3: 401 response triggers session cleanup', () => {
  const httpMethods = ['get', 'post', 'put', 'patch', 'delete'] as const;

  const pathArbitrary = fc.oneof(
    fc.constant('/api/v1/books'),
    fc.constant('/api/v1/books/123'),
    fc.constant('/api/v1/auth/refresh'),
    fc.constant('/api/v1/borrows'),
    fc.constant('/api/v1/borrows/456/return'),
    fc.constant('/api/v1/members'),
    fc.constant('/api/v1/members/789'),
    fc.stringMatching(/^\/api\/v1\/[a-z]+/)
  );

  const methodArbitrary = fc.constantFrom(...httpMethods);

  it('should call onUnauthorized for any 401 response regardless of path and method', async () => {
    await fc.assert(
      fc.asyncProperty(pathArbitrary, methodArbitrary, async (path, method) => {
        const onUnauthorized = vi.fn();
        const getToken = vi.fn().mockReturnValue('some-token');
        const showToast = vi.fn();

        const client = createApiClient({ getToken, onUnauthorized, showToast });

        // Mock the adapter to simulate a 401 response
        client.defaults.adapter = async (config) => {
          const error = {
            response: {
              status: 401,
              statusText: 'Unauthorized',
              headers: {},
              data: { detail: 'Not authenticated' },
              config,
            },
            config,
            isAxiosError: true,
            toJSON: () => ({}),
            name: 'AxiosError',
            message: 'Request failed with status code 401',
          };
          throw error;
        };

        try {
          await (client as any)[method](path);
        } catch {
          // Expected to throw
        }

        expect(onUnauthorized).toHaveBeenCalledTimes(1);
      }),
      { numRuns: 100 }
    );
  });
});

/**
 * Property 4: JWT role extraction round-trip
 *
 * *For any* valid JWT payload containing a `role` field with value in
 * {"admin", "staff", "member"}, decoding the token SHALL extract a `role`
 * value identical to the one originally encoded.
 *
 * **Validates: Requirements 2.1**
 */
describe('Property 4: JWT role extraction round-trip', () => {
  const roleArbitrary = fc.constantFrom('admin', 'staff', 'member');

  it('should decode the same role that was encoded for any role', () => {
    fc.assert(
      fc.property(
        roleArbitrary,
        fc.uuid(), // random user_id
        fc.integer({ min: 1700000000, max: 1800000000 }), // exp
        fc.integer({ min: 1600000000, max: 1700000000 }), // iat
        (role, userId, exp, iat) => {
          const token = createFakeJwt({
            user_id: userId,
            role,
            exp,
            iat,
          });

          const decoded = decodeToken(token);
          expect(decoded).not.toBeNull();
          expect(decoded!.role).toBe(role);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('should preserve user_id and timing claims alongside role', () => {
    fc.assert(
      fc.property(
        roleArbitrary,
        fc.uuid(),
        fc.integer({ min: 1700000000, max: 1800000000 }),
        fc.integer({ min: 1600000000, max: 1700000000 }),
        (role, userId, exp, iat) => {
          const token = createFakeJwt({
            user_id: userId,
            role,
            exp,
            iat,
          });

          const decoded = decodeToken(token);
          expect(decoded).not.toBeNull();
          expect(decoded!.user_id).toBe(userId);
          expect(decoded!.role).toBe(role);
          expect(decoded!.exp).toBe(exp);
          expect(decoded!.iat).toBe(iat);
        }
      ),
      { numRuns: 100 }
    );
  });
});
