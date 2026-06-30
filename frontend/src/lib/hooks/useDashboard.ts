"use client";

import { useQuery } from "@tanstack/react-query";

import { useApiClient, useAuth } from "@/lib/auth/useAuth";
import { getUserBorrows, getBorrows } from "@/lib/api/borrow-service";
import { getBooks } from "@/lib/api/book-service";
import { getMembers } from "@/lib/api/member-service";
import type { BorrowRecord } from "@/types/borrow";

interface MemberDashboardData {
  activeBorrowCount: number;
  booksDueWithin2Days: BorrowRecord[];
  totalOutstandingFines: number;
}

interface StaffDashboardData {
  totalBooks: number;
  totalActiveBorrows: number;
  totalMembers: number;
}

/**
 * Dashboard hook for member role.
 * Fetches user's borrows and derives:
 * - active borrow count
 * - books due within 2 days
 * - total outstanding fines
 */
export function useMemberDashboard() {
  const apiClient = useApiClient();
  const { user } = useAuth();
  const userId = user?.sub ?? "";

  return useQuery<MemberDashboardData>({
    queryKey: ["dashboard", "member", userId],
    queryFn: async () => {
      // Fetch all user borrows (use large page_size to get all active ones)
      const response = await getUserBorrows(apiClient, userId, {
        page: 1,
        page_size: 100,
      });

      const borrows = response.items;
      const now = new Date();
      const twoDaysFromNow = new Date(now.getTime() + 2 * 24 * 60 * 60 * 1000);

      const activeBorrows = borrows.filter(
        (b) => b.status === "active" || b.status === "overdue"
      );

      const booksDueWithin2Days = activeBorrows.filter((b) => {
        const dueDate = new Date(b.due_date);
        return dueDate <= twoDaysFromNow && dueDate >= now;
      });

      const totalOutstandingFines = borrows.reduce(
        (sum, b) => sum + (b.return_date === null ? b.fine_amount : 0),
        0
      );

      return {
        activeBorrowCount: activeBorrows.length,
        booksDueWithin2Days,
        totalOutstandingFines,
      };
    },
    enabled: !!userId,
    staleTime: 60 * 1000,
  });
}

/**
 * Dashboard hook for staff/admin role.
 * Fetches summary counts:
 * - total books (from GET /api/v1/books?page=1&page_size=1 total_count)
 * - total active borrows (from GET /api/v1/borrows?page=1&page_size=1 total_count)
 * - total members (from GET /api/v1/members?page=1&page_size=1 total_count)
 */
export function useStaffDashboard() {
  const apiClient = useApiClient();

  return useQuery<StaffDashboardData>({
    queryKey: ["dashboard", "staff"],
    queryFn: async () => {
      const [booksResponse, borrowsResponse, membersResponse] =
        await Promise.all([
          getBooks(apiClient, { page: 1, page_size: 1 }),
          getBorrows(apiClient, { page: 1, page_size: 1 }),
          getMembers(apiClient, { page: 1, page_size: 1 }),
        ]);

      return {
        totalBooks: booksResponse.total_count,
        totalActiveBorrows: borrowsResponse.total_count,
        totalMembers: membersResponse.total_count,
      };
    },
    staleTime: 60 * 1000,
  });
}
