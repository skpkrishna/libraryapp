import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios';
import { generateIdempotencyKey } from '@/lib/utils/idempotency';

const BOOK_SERVICE_BASE_URL = 'http://localhost:8001';
const BORROW_SERVICE_BASE_URL = 'http://localhost:8002';

export interface ApiClientOptions {
  getToken: () => string | null;
  onUnauthorized: () => void;
  showToast?: (message: string) => void;
}

export interface ParsedApiError {
  message: string;
  fieldErrors?: { field: string; message: string }[];
}

/**
 * Determines the base URL for a given request path based on the service routing rules.
 * - /api/v1/books/* and /api/v1/auth/* → Book Service (port 8001)
 * - /api/v1/borrows/* and /api/v1/members/* → Borrow Service (port 8002)
 */
export function getBaseUrl(path: string): string {
  if (path.startsWith('/api/v1/books') || path.startsWith('/api/v1/auth')) {
    return BOOK_SERVICE_BASE_URL;
  }
  if (path.startsWith('/api/v1/borrows') || path.startsWith('/api/v1/members')) {
    return BORROW_SERVICE_BASE_URL;
  }
  // Default to Book Service for unknown paths
  return BOOK_SERVICE_BASE_URL;
}

/**
 * Parses an API error response into a structured format.
 * Handles two backend error formats:
 * - Simple error: { detail: string }
 * - Validation error: { detail: [{ loc, msg, type }] }
 */
export function parseApiError(error: unknown): ParsedApiError {
  if (!axios.isAxiosError(error)) {
    return { message: 'An unexpected error occurred.' };
  }

  const axiosError = error as AxiosError;
  const responseData = axiosError.response?.data as Record<string, unknown> | undefined;

  if (!responseData || typeof responseData !== 'object') {
    return { message: 'An unexpected error occurred.' };
  }

  const detail = responseData.detail;

  // Simple error format: { detail: "error message" }
  if (typeof detail === 'string') {
    return { message: detail };
  }

  // Validation error format: { detail: [{ loc: [...], msg: "...", type: "..." }] }
  if (Array.isArray(detail)) {
    const fieldErrors = detail
      .filter(
        (item): item is { loc: (string | number)[]; msg: string; type: string } =>
          typeof item === 'object' &&
          item !== null &&
          Array.isArray(item.loc) &&
          typeof item.msg === 'string'
      )
      .map((item) => {
        // loc is typically ["body", "field_name"], we use the last element as field
        const field = String(item.loc[item.loc.length - 1]);
        return { field, message: item.msg };
      });

    if (fieldErrors.length > 0) {
      return {
        message: 'Validation failed. Please check the form fields.',
        fieldErrors,
      };
    }
  }

  // Fallback for unexpected format
  return { message: 'An unexpected error occurred.' };
}

/**
 * Creates a configured Axios instance with:
 * - Dual base URL routing (Book Service vs Borrow Service)
 * - Request interceptor: Authorization header + X-Idempotency-Key for state-changing requests
 * - Response interceptor: 401 handling, 5xx toasts, network error toasts
 */
export function createApiClient(options: ApiClientOptions): AxiosInstance {
  const { getToken, onUnauthorized, showToast } = options;

  const instance = axios.create();

  // Request interceptor
  instance.interceptors.request.use(
    (config: InternalAxiosRequestConfig) => {
      // Resolve full URL from path-based routing
      const url = config.url || '';
      if (!config.baseURL && !url.startsWith('http')) {
        config.baseURL = getBaseUrl(url);
      }

      // Attach Authorization header if token is available
      const token = getToken();
      if (token) {
        config.headers.set('Authorization', `Bearer ${token}`);
      }

      // Generate X-Idempotency-Key for state-changing requests
      const method = (config.method || '').toUpperCase();
      if (method === 'POST' || method === 'PATCH' || method === 'DELETE') {
        config.headers.set('X-Idempotency-Key', generateIdempotencyKey());
      }

      return config;
    },
    (error) => Promise.reject(error)
  );

  // Response interceptor
  instance.interceptors.response.use(
    (response) => response,
    (error: AxiosError) => {
      // Network error (no response received)
      if (!error.response) {
        showToast?.('Connection problem. Check your internet.');
        return Promise.reject(error);
      }

      const status = error.response.status;

      // 401 Unauthorized: clear token and redirect to login
      if (status === 401) {
        onUnauthorized();
        return Promise.reject(error);
      }

      // 5xx Server errors: show generic toast
      if (status >= 500 && status <= 599) {
        showToast?.('Something went wrong. Please try again.');
        return Promise.reject(error);
      }

      return Promise.reject(error);
    }
  );

  return instance;
}
