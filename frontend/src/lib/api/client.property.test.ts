import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AxiosError } from 'axios';
import * as fc from 'fast-check';
import { createApiClient, getBaseUrl, parseApiError } from '@/lib/api/client';

// Mock the idempotency module
vi.mock('@/lib/utils/idempotency', () => ({
  generateIdempotencyKey: vi.fn(() => 'mock-key'),
}));

// Feature: library-frontend, Property 1: Auth header injection
describe('Property 1: Auth header injection', () => {
  /**
   * Validates: Requirements 1.9, 12.1
   *
   * For any non-empty token string (without leading/trailing whitespace, as HTTP headers
   * normalize whitespace), the request interceptor SHALL attach Authorization: Bearer {token}.
   */
  it('attaches Authorization: Bearer {token} for any non-empty token string', async () => {
    await fc.assert(
      fc.asyncProperty(
        // Generate non-empty strings without leading/trailing whitespace (realistic JWT tokens)
        fc.string({ minLength: 1 }).filter((s) => s.trim().length > 0 && s === s.trim()),
        async (token) => {
          const mockGetToken = vi.fn(() => token);
          const mockOnUnauthorized = vi.fn();
          const mockShowToast = vi.fn();

          const client = createApiClient({
            getToken: mockGetToken,
            onUnauthorized: mockOnUnauthorized,
            showToast: mockShowToast,
          });

          const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
          client.defaults.adapter = mockAdapter;

          await client.get('/api/v1/books');

          const requestConfig = mockAdapter.mock.calls[0][0];
          expect(requestConfig.headers.get('Authorization')).toBe(`Bearer ${token}`);
        }
      ),
      { numRuns: 100 }
    );
  });
});

// Feature: library-frontend, Property 14: API routing by path prefix
describe('Property 14: API routing by path prefix', () => {
  /**
   * Validates: Requirements 12.3
   *
   * For any path starting with /api/v1/books or /api/v1/auth → returns http://localhost:8001
   * For any path starting with /api/v1/borrows or /api/v1/members → returns http://localhost:8002
   */
  it('routes /api/v1/books/* paths to Book Service (port 8001)', () => {
    fc.assert(
      fc.property(
        fc.string(),
        (suffix) => {
          const path = `/api/v1/books${suffix}`;
          expect(getBaseUrl(path)).toBe('http://localhost:8001');
        }
      ),
      { numRuns: 100 }
    );
  });

  it('routes /api/v1/auth/* paths to Book Service (port 8001)', () => {
    fc.assert(
      fc.property(
        fc.string(),
        (suffix) => {
          const path = `/api/v1/auth${suffix}`;
          expect(getBaseUrl(path)).toBe('http://localhost:8001');
        }
      ),
      { numRuns: 100 }
    );
  });

  it('routes /api/v1/borrows/* paths to Borrow Service (port 8002)', () => {
    fc.assert(
      fc.property(
        fc.string(),
        (suffix) => {
          const path = `/api/v1/borrows${suffix}`;
          expect(getBaseUrl(path)).toBe('http://localhost:8002');
        }
      ),
      { numRuns: 100 }
    );
  });

  it('routes /api/v1/members/* paths to Borrow Service (port 8002)', () => {
    fc.assert(
      fc.property(
        fc.string(),
        (suffix) => {
          const path = `/api/v1/members${suffix}`;
          expect(getBaseUrl(path)).toBe('http://localhost:8002');
        }
      ),
      { numRuns: 100 }
    );
  });
});

// Feature: library-frontend, Property 15: Error response parsing
describe('Property 15: Error response parsing', () => {
  /**
   * Validates: Requirements 12.5
   *
   * For any error response body conforming to {detail: string} or {detail: [{loc, msg, type}]},
   * the parser SHALL extract a message without throwing.
   */
  it('parses {detail: string} format without throwing for any string', () => {
    fc.assert(
      fc.property(
        fc.string(),
        (detailMsg) => {
          const error = new AxiosError('Error', '400', undefined, undefined, {
            status: 400,
            statusText: 'Bad Request',
            headers: {},
            config: {} as any,
            data: { detail: detailMsg },
          });

          const result = parseApiError(error);
          expect(result).toBeDefined();
          expect(typeof result.message).toBe('string');
          expect(result.message).toBe(detailMsg);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('parses {detail: [{loc, msg, type}]} format without throwing for any valid array', () => {
    const validationItemArb = fc.record({
      loc: fc.array(fc.oneof(fc.string(), fc.integer()), { minLength: 1 }),
      msg: fc.string(),
      type: fc.string(),
    });

    fc.assert(
      fc.property(
        fc.array(validationItemArb, { minLength: 1 }),
        (detailArray) => {
          const error = new AxiosError('Error', '422', undefined, undefined, {
            status: 422,
            statusText: 'Unprocessable Entity',
            headers: {},
            config: {} as any,
            data: { detail: detailArray },
          });

          const result = parseApiError(error);
          expect(result).toBeDefined();
          expect(typeof result.message).toBe('string');
          expect(result.message).toBe('Validation failed. Please check the form fields.');
          expect(result.fieldErrors).toBeDefined();
          expect(result.fieldErrors!.length).toBe(detailArray.length);
        }
      ),
      { numRuns: 100 }
    );
  });

  it('handles arbitrary response data without throwing', () => {
    fc.assert(
      fc.property(
        fc.anything(),
        (arbitraryData) => {
          const error = new AxiosError('Error', '500', undefined, undefined, {
            status: 500,
            statusText: 'Server Error',
            headers: {},
            config: {} as any,
            data: arbitraryData,
          });

          // Should never throw regardless of input
          expect(() => parseApiError(error)).not.toThrow();
          const result = parseApiError(error);
          expect(result).toBeDefined();
          expect(typeof result.message).toBe('string');
        }
      ),
      { numRuns: 100 }
    );
  });
});

// Feature: library-frontend, Property 16: Server error generic toast
describe('Property 16: Server error generic toast', () => {
  /**
   * Validates: Requirements 14.3
   *
   * For any status code in 500-599 range, the response interceptor SHALL call showToast
   * with the generic server error message.
   */
  it('triggers showToast for any 5xx status code (500-599)', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.integer({ min: 500, max: 599 }),
        async (statusCode) => {
          const mockGetToken = vi.fn(() => null);
          const mockOnUnauthorized = vi.fn();
          const mockShowToast = vi.fn();

          const client = createApiClient({
            getToken: mockGetToken,
            onUnauthorized: mockOnUnauthorized,
            showToast: mockShowToast,
          });

          const mockAdapter = vi.fn().mockRejectedValue(
            new AxiosError('Server Error', String(statusCode), undefined, {}, {
              status: statusCode,
              statusText: 'Server Error',
              headers: {},
              config: {} as any,
              data: {},
            })
          );
          client.defaults.adapter = mockAdapter;

          await expect(client.get('/api/v1/books')).rejects.toThrow();
          expect(mockShowToast).toHaveBeenCalledWith('Something went wrong. Please try again.');
        }
      ),
      { numRuns: 100 }
    );
  });
});
