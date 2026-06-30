"use client"

import { useState } from "react"
import { useBooks } from "@/lib/hooks/useBooks"
import { BookCard } from "@/components/books/BookCard"
import { Pagination } from "@/components/shared/Pagination"
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton"
import { ErrorState } from "@/components/shared/ErrorState"

export default function BooksPage() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)

  const { data, isLoading, isError, error, refetch } = useBooks({
    page,
    pageSize,
  })

  const totalPages = data ? Math.ceil(data.total_count / pageSize) : 0

  if (isLoading) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Book Catalog</h1>
        <LoadingSkeleton variant="card" count={6} />
      </div>
    )
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Book Catalog</h1>
        <ErrorState
          message={error?.message || "Failed to load books"}
          onRetry={() => refetch()}
        />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Book Catalog</h1>

      {data && data.items.length > 0 ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data.items.map((book) => (
              <BookCard key={book.id} book={book} />
            ))}
          </div>

          <Pagination
            currentPage={page}
            totalPages={totalPages}
            pageSize={pageSize}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size)
              setPage(1)
            }}
            pageSizeOptions={[10, 20, 50]}
          />
        </>
      ) : (
        <p className="text-center text-muted-foreground py-12">
          No books found in the catalog.
        </p>
      )}
    </div>
  )
}
