"use client"

import { useState } from "react"
import axios from "axios"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog"
import { RouteGuard } from "@/components/auth/RouteGuard"
import { BookTable } from "@/components/books/BookTable"
import { BookForm } from "@/components/books/BookForm"
import { ConfirmDialog } from "@/components/shared/ConfirmDialog"
import { ErrorState } from "@/components/shared/ErrorState"
import { useBooks, useDeleteBook } from "@/lib/hooks/useBooks"
import { parseApiError } from "@/lib/api/client"
import { PlusIcon } from "lucide-react"
import type { Book } from "@/types/book"

export default function ManageBooksPage() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)

  const { data, isLoading, isError, error, refetch } = useBooks({
    page,
    pageSize,
  })

  const deleteBook = useDeleteBook()

  // Dialog state
  const [formOpen, setFormOpen] = useState(false)
  const [formMode, setFormMode] = useState<"create" | "edit">("create")
  const [selectedBook, setSelectedBook] = useState<Book | undefined>(undefined)

  // Delete confirmation state
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [bookToDelete, setBookToDelete] = useState<Book | undefined>(undefined)

  const handleCreate = () => {
    setFormMode("create")
    setSelectedBook(undefined)
    setFormOpen(true)
  }

  const handleEdit = (book: Book) => {
    setFormMode("edit")
    setSelectedBook(book)
    setFormOpen(true)
  }

  const handleDeleteClick = (book: Book) => {
    setBookToDelete(book)
    setDeleteOpen(true)
  }

  const handleDeleteConfirm = async () => {
    if (!bookToDelete) return

    try {
      await deleteBook.mutateAsync(bookToDelete.id)
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.status === 409) {
        toast.error("Cannot delete this book while it has active borrows")
      } else {
        const parsed = parseApiError(err)
        toast.error(parsed.message)
      }
    }
  }

  const handleFormSuccess = () => {
    setFormOpen(false)
    setSelectedBook(undefined)
  }

  return (
    <RouteGuard allowedRoles={["staff", "admin"]}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold">Manage Books</h1>
          <Button onClick={handleCreate}>
            <PlusIcon data-icon="inline-start" />
            Create Book
          </Button>
        </div>

        {isError ? (
          <ErrorState
            message={error?.message || "Failed to load books"}
            onRetry={() => refetch()}
          />
        ) : (
          <BookTable
            books={data?.items ?? []}
            totalCount={data?.total_count ?? 0}
            page={page}
            pageSize={pageSize}
            isLoading={isLoading}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size)
              setPage(1)
            }}
            onEdit={handleEdit}
            onDelete={handleDeleteClick}
          />
        )}
      </div>

      {/* Create/Edit Dialog */}
      <Dialog open={formOpen} onOpenChange={setFormOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {formMode === "create" ? "Create Book" : "Edit Book"}
            </DialogTitle>
            <DialogDescription>
              {formMode === "create"
                ? "Add a new book to the library catalog."
                : "Update the book details."}
            </DialogDescription>
          </DialogHeader>
          <BookForm
            mode={formMode}
            book={selectedBook}
            onSuccess={handleFormSuccess}
            onCancel={() => setFormOpen(false)}
          />
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete Book"
        description={`Are you sure you want to delete "${bookToDelete?.title}"? This action cannot be undone.`}
        confirmLabel="Delete"
        cancelLabel="Cancel"
        onConfirm={handleDeleteConfirm}
        variant="destructive"
      />
    </RouteGuard>
  )
}
