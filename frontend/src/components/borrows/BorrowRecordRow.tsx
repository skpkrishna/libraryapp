"use client";

import { TableRow, TableCell } from "@/components/ui/table";
import { formatDate, formatCurrency } from "@/lib/utils/format";
import type { BorrowRecord, BorrowStatus } from "@/types/borrow";

interface BorrowRecordRowProps {
  record: BorrowRecord;
  memberName?: string;
  bookTitle?: string;
}

const statusConfig: Record<BorrowStatus, { label: string; className: string }> =
  {
    active: {
      label: "Active",
      className:
        "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300",
    },
    returned: {
      label: "Returned",
      className:
        "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300",
    },
    overdue: {
      label: "Overdue",
      className:
        "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300",
    },
  };

export function BorrowRecordRow({ record, memberName, bookTitle }: BorrowRecordRowProps) {
  const status = statusConfig[record.status];

  return (
    <TableRow>
      <TableCell>
        {bookTitle ? (
          <span className="font-medium">{bookTitle}</span>
        ) : (
          <span className="font-mono text-xs">{record.book_id}</span>
        )}
      </TableCell>
      <TableCell>
        {memberName ? (
          <span className="font-medium">{memberName}</span>
        ) : (
          <span className="font-mono text-xs">{record.member_id}</span>
        )}
      </TableCell>
      <TableCell>{formatDate(record.borrow_date)}</TableCell>
      <TableCell>{formatDate(record.due_date)}</TableCell>
      <TableCell>
        {record.return_date ? formatDate(record.return_date) : "—"}
      </TableCell>
      <TableCell>
        <span
          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${status.className}`}
        >
          {status.label}
        </span>
      </TableCell>
      <TableCell>{formatCurrency(record.fine_amount)}</TableCell>
    </TableRow>
  );
}
