import { AxiosInstance } from 'axios';
import { Book, BookCreate, BookUpdate, PaginatedBooks } from '@/types/book';
import { LoginRequest, LoginResponse, RegisterRequest, UserResponse } from '@/types/auth';
import { PaginationParams } from '@/types/api';

/**
 * Fetches a paginated list of books from the Book Service.
 */
export async function getBooks(
  client: AxiosInstance,
  params: PaginationParams
): Promise<PaginatedBooks> {
  const response = await client.get<PaginatedBooks>('/api/v1/books', {
    params: { page: params.page, page_size: params.page_size },
  });
  return response.data;
}

/**
 * Fetches a single book by ID from the Book Service.
 */
export async function getBook(
  client: AxiosInstance,
  id: string
): Promise<Book> {
  const response = await client.get<Book>(`/api/v1/books/${id}`);
  return response.data;
}

/**
 * Creates a new book in the Book Service.
 */
export async function createBook(
  client: AxiosInstance,
  data: BookCreate
): Promise<Book> {
  const response = await client.post<Book>('/api/v1/books/', data);
  return response.data;
}

/**
 * Updates an existing book by ID with partial data.
 */
export async function updateBook(
  client: AxiosInstance,
  id: string,
  data: BookUpdate
): Promise<Book> {
  const response = await client.patch<Book>(`/api/v1/books/${id}`, data);
  return response.data;
}

/**
 * Deletes a book by ID from the Book Service.
 */
export async function deleteBook(
  client: AxiosInstance,
  id: string
): Promise<void> {
  await client.delete(`/api/v1/books/${id}`);
}

/**
 * Authenticates a user with email and password.
 */
export async function login(
  client: AxiosInstance,
  data: LoginRequest
): Promise<LoginResponse> {
  const response = await client.post<LoginResponse>('/api/v1/auth/login', data);
  return response.data;
}

/**
 * Registers a new user (admin only).
 */
export async function register(
  client: AxiosInstance,
  data: RegisterRequest
): Promise<UserResponse> {
  const response = await client.post<UserResponse>('/api/v1/auth/register', data);
  return response.data;
}

/**
 * Refreshes the current JWT token.
 */
export async function refreshToken(
  client: AxiosInstance
): Promise<LoginResponse> {
  const response = await client.post<LoginResponse>('/api/v1/auth/refresh');
  return response.data;
}
