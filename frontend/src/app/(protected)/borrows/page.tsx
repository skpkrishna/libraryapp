"use client";

import { useState, useMemo } from "react";

import { RouteGuard } from "@/components/auth/RouteGuard";
import { BorrowRecordRow } from "@/components/borrows/BorrowRecordRow";
import { Pagination } from "@/components/shared/Pagination";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { ErrorState } from "@/components/shared/ErrorState";
import {
  Table,
  TableHeader,
  TableHead,
  TableBody,
  TableRow,
} from "@/components/ui/table";
import { useBorrows } from "@/lib/hooks/useBorrows";
import { useMembers } from "@/lib/hooks/useMembers";
import { useBooks } from "@/lib/hooks/useBooks";

export default function BorrowsPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const { data, isLoading, isError, error, refetch } = useBorrows({
    page,
    pageSize,
  });

  // Fetch members and books for name resolution
  const { data: membersData } = useMembers({ page: 1, pageSize: 100 });
  const { data: booksData } = useBooks({ page: 1, pageSize: 100 });

  // Build lookup maps: id → name/title
  const memberNameMap = useMemo(() => {
    const map: Record<string, string> = {};
    if (membersData?.items) {
      membersData.items.forEach((m) => {
        map[m.id] = m.name;
      });
    }
    return map;
  }, [membersData]);

  const bookTitleMap = useMemo(() => {
    const map: Record<string, string> = {};
    if (booksData?.items) {
      booksData.items.forEach((b) => {
        map[b.id] = b.title;
      });
    }
    return map;
  }, [booksData]);

  const totalPages = data ? Math.ceil(data.total_count / pageSize) : 0;

  return (
    <RouteGuard allowedRoles={["staff", "admin"]}>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Borrow Records</h1>

        {isLoading && <LoadingSkeleton variant="table" count={6} />}

        {isError && (
          <ErrorState
            message={error?.message || "Failed to load borrow records"}
            onRetry={() => refetch()}
          />
        )}

        {data && data.items.length > 0 && (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Book</TableHead>
                  <TableHead>Member</TableHead>
                  <TableHead>Borrow Date</TableHead>
                  <TableHead>Due Date</TableHead>
                  <TableHead>Return Date</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Fine</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((record) => (
                  <BorrowRecordRow
                    key={record.id}
                    record={record}
                    memberName={memberNameMap[record.member_id]}
                    bookTitle={bookTitleMap[record.book_id]}
                  />
                ))}
              </TableBody>
            </Table>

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
          </>
        )}

        {data && data.items.length === 0 && (
          <p className="text-center text-muted-foreground py-12">
            No borrow records found.
          </p>
        )}
      </div>
    </RouteGuard>
  );
}
