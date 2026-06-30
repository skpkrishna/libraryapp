"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { BorrowButton } from "@/components/borrows/BorrowButton";
import { PermissionGate } from "@/components/auth/PermissionGate";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { useAuth } from "@/lib/auth/useAuth";
import { useBook, useDeleteBook } from "@/lib/hooks/useBooks";

interface BookDetailViewProps {
  bookId: string;
}

export function BookDetailView({ bookId }: BookDetailViewProps) {
  const router = useRouter();
  const { user } = useAuth();
  const { data: book, isLoading, error } = useBook(bookId);
  const deleteBookMutation = useDeleteBook();
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);

  if (isLoading) {
    return <LoadingSkeleton variant="detail" />;
  }

  // Handle 404 — book not found
  if (error) {
    const status = (error as { response?: { status?: number } })?.response?.status;
    if (status === 404) {
      return (
        <div className="flex flex-col items-center justify-center gap-4 py-12 text-center">
          <h2 className="text-xl font-semibold">Book not found</h2>
          <p className="text-sm text-muted-foreground">
            The book you are looking for does not exist or has been removed.
          </p>
          <Link
            href="/books"
            className="text-sm text-primary underline underline-offset-4 hover:text-primary/80"
          >
            Back to catalog
          </Link>
        </div>
      );
    }

    // Generic error
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-12 text-center">
        <h2 className="text-xl font-semibold">Error loading book</h2>
        <p className="text-sm text-muted-foreground">
          Something went wrong while loading book details.
        </p>
        <Link
          href="/books"
          className="text-sm text-primary underline underline-offset-4 hover:text-primary/80"
        >
          Back to catalog
        </Link>
      </div>
    );
  }

  if (!book) {
    return null;
  }

  const isAvailable = book.available_quantity > 0;
  const canBorrow = user?.role === "member" || user?.role === "staff" || user?.role === "admin";

  const handleDelete = () => {
    deleteBookMutation.mutate(bookId, {
      onSuccess: () => {
        router.push("/books");
      },
      onError: (err) => {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 409) {
          toast.error("Cannot delete this book while it has active borrows.");
        } else {
          toast.error("Failed to delete book. Please try again.");
        }
      },
    });
  };

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-bold">{book.title}</h1>
        <p className="text-lg text-muted-foreground">by {book.author}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1">
          <p className="text-sm font-medium text-muted-foreground">ISBN</p>
          <p className="text-sm">{book.isbn}</p>
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-muted-foreground">
            Total Quantity
          </p>
          <p className="text-sm">{book.total_quantity}</p>
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-muted-foreground">
            Available Quantity
          </p>
          <p className="text-sm">{book.available_quantity}</p>
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-muted-foreground">
            Availability
          </p>
          {isAvailable ? (
            <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800 dark:bg-green-900/30 dark:text-green-400">
              Available
            </span>
          ) : (
            <span className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-800 dark:bg-red-900/30 dark:text-red-400">
              Unavailable
            </span>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-2 pt-4">
        {/* Borrow button for members when available */}
        {canBorrow && isAvailable && (
          <BorrowButton bookId={bookId} />
        )}

        {/* Unavailable indicator for members when not available */}
        {canBorrow && !isAvailable && (
          <Button disabled aria-label="Book unavailable">
            Unavailable
          </Button>
        )}

        {/* Edit button — staff/admin only */}
        <PermissionGate action="edit_book">
          <Button
            variant="outline"
            onClick={() => router.push(`/books/manage?edit=${bookId}`)}
            aria-label="Edit book"
          >
            Edit
          </Button>
        </PermissionGate>

        {/* Delete button — staff/admin only */}
        <PermissionGate action="delete_book">
          <Button
            variant="destructive"
            onClick={() => setShowDeleteDialog(true)}
            aria-label="Delete book"
          >
            Delete
          </Button>
        </PermissionGate>
      </div>

      <ConfirmDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        title="Delete Book"
        description={`Are you sure you want to delete "${book.title}"? This action cannot be undone.`}
        confirmLabel="Delete"
        cancelLabel="Cancel"
        onConfirm={handleDelete}
        variant="destructive"
      />
    </div>
  );
}
