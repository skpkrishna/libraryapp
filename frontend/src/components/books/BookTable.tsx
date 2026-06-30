"use client"

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { Pagination } from "@/components/shared/Pagination"
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton"
import { PencilIcon, TrashIcon } from "lucide-react"
import type { Book } from "@/types/book"

interface BookTableProps {
  books: Book[]
  totalCount: number
  page: number
  pageSize: number
  isLoading: boolean
  onPageChange: (page: number) => void
  onPageSizeChange: (size: number) => void
  onEdit: (book: Book) => void
  onDelete: (book: Book) => void
}

export function BookTable({
  books,
  totalCount,
  page,
  pageSize,
  isLoading,
  onPageChange,
  onPageSizeChange,
  onEdit,
  onDelete,
}: BookTableProps) {
  const totalPages = Math.ceil(totalCount / pageSize)

  if (isLoading) {
    return <LoadingSkeleton variant="table" count={5} />
  }

  if (books.length === 0) {
    return (
      <p className="text-center text-muted-foreground py-12">
        No books found. Create one to get started.
      </p>
    )
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Title</TableHead>
              <TableHead>Author</TableHead>
              <TableHead>ISBN</TableHead>
              <TableHead>Total Qty</TableHead>
              <TableHead>Available Qty</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {books.map((book) => (
              <TableRow key={book.id}>
                <TableCell className="font-medium">{book.title}</TableCell>
                <TableCell>{book.author}</TableCell>
                <TableCell className="font-mono text-xs">{book.isbn}</TableCell>
                <TableCell>{book.total_quantity}</TableCell>
                <TableCell>{book.available_quantity}</TableCell>
                <TableCell className="text-right">
                  <div className="flex justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      onClick={() => onEdit(book)}
                      aria-label={`Edit ${book.title}`}
                    >
                      <PencilIcon />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      onClick={() => onDelete(book)}
                      aria-label={`Delete ${book.title}`}
                    >
                      <TrashIcon />
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>

      {totalPages > 1 && (
        <Pagination
          currentPage={page}
          totalPages={totalPages}
          pageSize={pageSize}
          onPageChange={onPageChange}
          onPageSizeChange={onPageSizeChange}
          pageSizeOptions={[10, 20, 50]}
        />
      )}
    </div>
  )
}
