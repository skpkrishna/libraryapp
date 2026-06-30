"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { useApiClient } from "@/lib/auth/useAuth";
import {
  getBorrows,
  getUserBorrows,
  createBorrow,
  returnBorrow,
} from "@/lib/api/borrow-service";
import { formatDate } from "@/lib/utils/format";
import type { BorrowRequest, BorrowRecord } from "@/types/borrow";

/**
 * Fetches a paginated list of all borrow records (staff/admin).
 */
export function useBorrows(params: { page: number; pageSize: number }) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["borrows", params.page, params.pageSize],
    queryFn: () =>
      getBorrows(apiClient, { page: params.page, page_size: params.pageSize }),
    staleTime: 30 * 1000,
  });
}

/**
 * Fetches a paginated list of borrow records for a specific user.
 */
export function useUserBorrows(
  userId: string,
  params: { page: number; pageSize: number }
) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["borrows", "user", userId, params.page, params.pageSize],
    queryFn: () =>
      getUserBorrows(apiClient, userId, {
        page: params.page,
        page_size: params.pageSize,
      }),
    enabled: !!userId,
    staleTime: 30 * 1000,
  });
}

/**
 * Mutation hook for creating a new borrow record.
 * Invalidates borrows and books caches on success.
 */
export function useCreateBorrow() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: BorrowRequest) => createBorrow(apiClient, data),
    onSuccess: (result: BorrowRecord) => {
      queryClient.invalidateQueries({ queryKey: ["borrows"] });
      queryClient.invalidateQueries({ queryKey: ["books"] });
      toast.success(`Book borrowed successfully. Due date: ${formatDate(result.due_date)}`);
    },
  });
}

/**
 * Mutation hook for returning a borrowed book.
 * Invalidates borrows and books caches on success.
 */
export function useReturnBorrow() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (borrowId: string) => returnBorrow(apiClient, borrowId),
    onSuccess: (result: BorrowRecord) => {
      queryClient.invalidateQueries({ queryKey: ["borrows"] });
      queryClient.invalidateQueries({ queryKey: ["books"] });
      if (result.fine_amount > 0) {
        toast.success(
          `Book returned. Fine amount: $${result.fine_amount.toFixed(2)}`
        );
      } else {
        toast.success("Book returned successfully");
      }
    },
  });
}
