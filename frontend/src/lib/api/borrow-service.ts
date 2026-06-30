import { AxiosInstance } from 'axios';
import { BorrowRecord, BorrowRequest, PaginatedBorrows } from '@/types/borrow';
import { PaginationParams } from '@/types/api';

/**
 * Fetches a paginated list of all borrow records (staff/admin).
 */
export async function getBorrows(
  client: AxiosInstance,
  params: PaginationParams
): Promise<PaginatedBorrows> {
  const response = await client.get<PaginatedBorrows>('/api/v1/borrows', {
    params: { page: params.page, page_size: params.page_size },
  });
  return response.data;
}

/**
 * Creates a new borrow record for the authenticated user.
 */
export async function createBorrow(
  client: AxiosInstance,
  data: BorrowRequest
): Promise<BorrowRecord> {
  const response = await client.post<BorrowRecord>('/api/v1/borrows/', data);
  return response.data;
}

/**
 * Marks a borrow record as returned.
 */
export async function returnBorrow(
  client: AxiosInstance,
  borrowId: string
): Promise<BorrowRecord> {
  const response = await client.post<BorrowRecord>(
    `/api/v1/borrows/${borrowId}/return`
  );
  return response.data;
}

/**
 * Fetches a paginated list of borrow records for a specific user.
 */
export async function getUserBorrows(
  client: AxiosInstance,
  userId: string,
  params: PaginationParams
): Promise<PaginatedBorrows> {
  const response = await client.get<PaginatedBorrows>(
    `/api/v1/borrows/user/${userId}`,
    { params: { page: params.page, page_size: params.page_size } }
  );
  return response.data;
}
