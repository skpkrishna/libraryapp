"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useMemberDashboard } from "@/lib/hooks/useDashboard";
import { formatCurrency } from "@/lib/utils/format";
import { formatDueDate } from "@/lib/utils/format";

export function MemberDashboard() {
  const { data, isLoading, isError, error } = useMemberDashboard();

  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <Card key={i}>
            <CardHeader>
              <Skeleton className="h-4 w-24" />
            </CardHeader>
            <CardContent>
              <Skeleton className="h-8 w-16" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-md border border-destructive/50 bg-destructive/10 p-4 text-destructive">
        <p>Failed to load dashboard data.</p>
        <p className="text-sm">{error?.message ?? "An unexpected error occurred."}</p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      <Card>
        <CardHeader>
          <CardTitle>Active Borrows</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-3xl font-bold">{data?.activeBorrowCount ?? 0}</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Due Soon</CardTitle>
        </CardHeader>
        <CardContent>
          {data?.booksDueWithin2Days && data.booksDueWithin2Days.length > 0 ? (
            <ul className="space-y-2">
              {data.booksDueWithin2Days.map((borrow) => (
                <li key={borrow.id} className="flex justify-between text-sm">
                  <span className="font-medium truncate">{borrow.book_id}</span>
                  <span className="text-muted-foreground ml-2 shrink-0">
                    {formatDueDate(borrow.due_date)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">No books due soon</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Outstanding Fines</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-3xl font-bold">
            {formatCurrency(data?.totalOutstandingFines ?? 0)}
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
