import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import axios, { AxiosError } from 'axios';
import { createApiClient, getBaseUrl, parseApiError } from './client';

// Mock the idempotency module
vi.mock('@/lib/utils/idempotency', () => ({
  generateIdempotencyKey: vi.fn(() => 'mock-uuid-v4-key'),
}));

describe('getBaseUrl', () => {
  it('routes /api/v1/books paths to Book Service (port 8001)', () => {
    expect(getBaseUrl('/api/v1/books')).toBe('http://localhost:8001');
    expect(getBaseUrl('/api/v1/books/123')).toBe('http://localhost:8001');
    expect(getBaseUrl('/api/v1/books?page=1')).toBe('http://localhost:8001');
  });

  it('routes /api/v1/auth paths to Book Service (port 8001)', () => {
    expect(getBaseUrl('/api/v1/auth/login')).toBe('http://localhost:8001');
    expect(getBaseUrl('/api/v1/auth/register')).toBe('http://localhost:8001');
    expect(getBaseUrl('/api/v1/auth/refresh')).toBe('http://localhost:8001');
  });

  it('routes /api/v1/borrows paths to Borrow Service (port 8002)', () => {
    expect(getBaseUrl('/api/v1/borrows')).toBe('http://localhost:8002');
    expect(getBaseUrl('/api/v1/borrows/123/return')).toBe('http://localhost:8002');
  });

  it('routes /api/v1/members paths to Borrow Service (port 8002)', () => {
    expect(getBaseUrl('/api/v1/members')).toBe('http://localhost:8002');
    expect(getBaseUrl('/api/v1/members/456')).toBe('http://localhost:8002');
  });

  it('defaults to Book Service for unknown paths', () => {
    expect(getBaseUrl('/api/v1/unknown')).toBe('http://localhost:8001');
    expect(getBaseUrl('/other')).toBe('http://localhost:8001');
  });
});

describe('parseApiError', () => {
  it('returns generic message for non-Axios errors', () => {
    const result = parseApiError(new Error('random error'));
    expect(result).toEqual({ message: 'An unexpected error occurred.' });
  });

  it('returns generic message for Axios error with no response data', () => {
    const error = new AxiosError('Network Error');
    const result = parseApiError(error);
    expect(result).toEqual({ message: 'An unexpected error occurred.' });
  });

  it('parses simple string detail error', () => {
    const error = new AxiosError('Bad Request', '400', undefined, undefined, {
      status: 400,
      statusText: 'Bad Request',
      headers: {},
      config: {} as any,
      data: { detail: 'Invalid credentials' },
    });
    const result = parseApiError(error);
    expect(result).toEqual({ message: 'Invalid credentials' });
  });

  it('parses validation error array detail', () => {
    const error = new AxiosError('Unprocessable Entity', '422', undefined, undefined, {
      status: 422,
      statusText: 'Unprocessable Entity',
      headers: {},
      config: {} as any,
      data: {
        detail: [
          { loc: ['body', 'isbn'], msg: 'ISBN must be exactly 13 digits', type: 'value_error' },
          { loc: ['body', 'title'], msg: 'Title is required', type: 'value_error' },
        ],
      },
    });
    const result = parseApiError(error);
    expect(result.message).toBe('Validation failed. Please check the form fields.');
    expect(result.fieldErrors).toEqual([
      { field: 'isbn', message: 'ISBN must be exactly 13 digits' },
      { field: 'title', message: 'Title is required' },
    ]);
  });

  it('returns generic message for unexpected response format', () => {
    const error = new AxiosError('Server Error', '500', undefined, undefined, {
      status: 500,
      statusText: 'Internal Server Error',
      headers: {},
      config: {} as any,
      data: { error: 'something unexpected' },
    });
    const result = parseApiError(error);
    expect(result).toEqual({ message: 'An unexpected error occurred.' });
  });

  it('handles empty validation array as fallback', () => {
    const error = new AxiosError('Unprocessable Entity', '422', undefined, undefined, {
      status: 422,
      statusText: 'Unprocessable Entity',
      headers: {},
      config: {} as any,
      data: { detail: [] },
    });
    const result = parseApiError(error);
    expect(result).toEqual({ message: 'An unexpected error occurred.' });
  });

  it('handles malformed array items gracefully', () => {
    const error = new AxiosError('Unprocessable Entity', '422', undefined, undefined, {
      status: 422,
      statusText: 'Unprocessable Entity',
      headers: {},
      config: {} as any,
      data: { detail: [{ invalid: true }, null, 'string'] },
    });
    const result = parseApiError(error);
    expect(result).toEqual({ message: 'An unexpected error occurred.' });
  });
});

describe('createApiClient', () => {
  let mockGetToken: ReturnType<typeof vi.fn<() => string | null>>;
  let mockOnUnauthorized: ReturnType<typeof vi.fn<() => void>>;
  let mockShowToast: ReturnType<typeof vi.fn<(message: string) => void>>;

  beforeEach(() => {
    mockGetToken = vi.fn<() => string | null>(() => null);
    mockOnUnauthorized = vi.fn<() => void>();
    mockShowToast = vi.fn<(message: string) => void>();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  describe('request interceptor', () => {
    it('attaches Authorization header when token is available', async () => {
      mockGetToken.mockReturnValue('test-jwt-token');

      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      // Mock the actual HTTP request
      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.get('/api/v1/books');

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('Authorization')).toBe('Bearer test-jwt-token');
    });

    it('does not attach Authorization header when token is null', async () => {
      mockGetToken.mockReturnValue(null);

      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.get('/api/v1/books');

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('Authorization')).toBeUndefined();
    });

    it('attaches X-Idempotency-Key for POST requests', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 201, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.post('/api/v1/books', { title: 'Test' });

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('X-Idempotency-Key')).toBe('mock-uuid-v4-key');
    });

    it('attaches X-Idempotency-Key for PATCH requests', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.patch('/api/v1/books/123', { title: 'Updated' });

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('X-Idempotency-Key')).toBe('mock-uuid-v4-key');
    });

    it('attaches X-Idempotency-Key for DELETE requests', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.delete('/api/v1/books/123');

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('X-Idempotency-Key')).toBe('mock-uuid-v4-key');
    });

    it('does NOT attach X-Idempotency-Key for GET requests', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.get('/api/v1/books');

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.headers.get('X-Idempotency-Key')).toBeUndefined();
    });

    it('sets base URL based on path routing', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockResolvedValue({ status: 200, data: {} });
      client.defaults.adapter = mockAdapter;

      await client.get('/api/v1/borrows');

      const requestConfig = mockAdapter.mock.calls[0][0];
      expect(requestConfig.baseURL).toBe('http://localhost:8002');
    });
  });

  describe('response interceptor', () => {
    it('calls onUnauthorized on 401 response', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockRejectedValue(
        new AxiosError('Unauthorized', '401', undefined, {}, {
          status: 401,
          statusText: 'Unauthorized',
          headers: {},
          config: {} as any,
          data: { detail: 'Not authenticated' },
        })
      );
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/books')).rejects.toThrow();
      expect(mockOnUnauthorized).toHaveBeenCalled();
    });

    it('shows generic toast on 5xx errors', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockRejectedValue(
        new AxiosError('Internal Server Error', '500', undefined, {}, {
          status: 500,
          statusText: 'Internal Server Error',
          headers: {},
          config: {} as any,
          data: { detail: 'Something broke' },
        })
      );
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/books')).rejects.toThrow();
      expect(mockShowToast).toHaveBeenCalledWith('Something went wrong. Please try again.');
    });

    it('shows generic toast on 503 errors', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockRejectedValue(
        new AxiosError('Service Unavailable', '503', undefined, {}, {
          status: 503,
          statusText: 'Service Unavailable',
          headers: {},
          config: {} as any,
          data: {},
        })
      );
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/borrows')).rejects.toThrow();
      expect(mockShowToast).toHaveBeenCalledWith('Something went wrong. Please try again.');
    });

    it('shows network error toast when no response received', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const networkError = new AxiosError('Network Error', 'ERR_NETWORK');
      // No response property → network error
      const mockAdapter = vi.fn().mockRejectedValue(networkError);
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/books')).rejects.toThrow();
      expect(mockShowToast).toHaveBeenCalledWith('Connection problem. Check your internet.');
    });

    it('does not show toast for 4xx errors other than 401', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockRejectedValue(
        new AxiosError('Not Found', '404', undefined, {}, {
          status: 404,
          statusText: 'Not Found',
          headers: {},
          config: {} as any,
          data: { detail: 'Resource not found' },
        })
      );
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/books/999')).rejects.toThrow();
      expect(mockShowToast).not.toHaveBeenCalled();
      expect(mockOnUnauthorized).not.toHaveBeenCalled();
    });

    it('does not call onUnauthorized for non-401 errors', async () => {
      const client = createApiClient({
        getToken: mockGetToken,
        onUnauthorized: mockOnUnauthorized,
        showToast: mockShowToast,
      });

      const mockAdapter = vi.fn().mockRejectedValue(
        new AxiosError('Forbidden', '403', undefined, {}, {
          status: 403,
          statusText: 'Forbidden',
          headers: {},
          config: {} as any,
          data: { detail: 'Insufficient permissions' },
        })
      );
      client.defaults.adapter = mockAdapter;

      await expect(client.get('/api/v1/books/manage')).rejects.toThrow();
      expect(mockOnUnauthorized).not.toHaveBeenCalled();
    });
  });
});
