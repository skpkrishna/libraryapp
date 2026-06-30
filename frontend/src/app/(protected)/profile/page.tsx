"use client";

import { useState } from "react";

import { useAuth } from "@/lib/auth/useAuth";
import { useUserBorrows } from "@/lib/hooks/useBorrows";
import { ReturnButton } from "@/components/borrows/ReturnButton";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { ErrorState } from "@/components/shared/ErrorState";
import { formatDate, formatDueDate } from "@/lib/utils/format";
import {
  Table,
  TableHeader,
  TableHead,
  TableBody,
  TableRow,
  TableCell,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Pagination } from "@/components/shared/Pagination";
import type { BorrowRecord } from "@/types/borrow";

export default function ProfilePage() {
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const userId = user?.sub ?? "";
  const { data, isLoading, isError, error, refetch } = useUserBorrows(userId, {
    page,
    pageSize,
  });

  const activeBorrows = data?.items.filter(
    (record: BorrowRecord) => record.status === "active" || record.status === "overdue"
  ) ?? [];

  const returnedBorrows = data?.items.filter(
    (record: BorrowRecord) => record.status === "returned"
  ) ?? [];

  const totalPages = data ? Math.ceil(data.total_count / pageSize) : 0;

  return (
    <div className="space-y-8">
      {/* User Info Section */}
      <section className="space-y-2">
        <h1 className="text-2xl font-bold">My Profile</h1>
        {user && (
          <div className="flex items-center gap-3">
            <span className="text-muted-foreground">Role:</span>
            <Badge variant="secondary" className="capitalize">
              {user.role}
            </Badge>
          </div>
        )}
      </section>

      {/* Active Borrows Section */}
      <section className="space-y-4">
        <h2 className="text-xl font-semibold">Active Borrows</h2>

        {isLoading && <LoadingSkeleton variant="table" count={4} />}

        {isError && (
          <ErrorState
            message={error?.message || "Failed to load your borrows"}
            onRetry={() => refetch()}
          />
        )}

        {data && activeBorrows.length > 0 && (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Book ID</TableHead>
                <TableHead>Borrow Date</TableHead>
                <TableHead>Due Date</TableHead>
                <TableHead>Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {activeBorrows.map((record: BorrowRecord) => (
                <TableRow key={record.id}>
                  <TableCell className="font-medium">{record.book_id}</TableCell>
                  <TableCell>{formatDate(record.borrow_date)}</TableCell>
                  <TableCell>{formatDueDate(record.due_date)}</TableCell>
                  <TableCell>
                    <ReturnButton borrowId={record.id} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}

        {data && activeBorrows.length === 0 && !isLoading && (
          <p className="text-center text-muted-foreground py-8">
            No active borrows.
          </p>
        )}
      </section>

      {/* Returned Borrows Section */}
      {data && returnedBorrows.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-xl font-semibold">Returned</h2>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Book ID</TableHead>
                <TableHead>Borrow Date</TableHead>
                <TableHead>Due Date</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {returnedBorrows.map((record: BorrowRecord) => (
                <TableRow key={record.id}>
                  <TableCell className="font-medium">{record.book_id}</TableCell>
                  <TableCell>{formatDate(record.borrow_date)}</TableCell>
                  <TableCell>{formatDate(record.due_date)}</TableCell>
                  <TableCell>
                    <Badge variant="outline">Returned</Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </section>
      )}

      {/* Pagination */}
      {data && data.items.length > 0 && (
        <Pagination
          currentPage={page}
          totalPages={totalPages}
          pageSize={pageSize}
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setPage(1);
          }}
          pageSizeOptions={[10, 20, 50]}
        />
      )}
    </div>
  );
}
