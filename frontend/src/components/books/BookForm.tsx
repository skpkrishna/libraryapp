"use client"

import { useEffect } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import axios from "axios"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useCreateBook, useUpdateBook } from "@/lib/hooks/useBooks"
import { bookCreateSchema, type BookCreateInput } from "@/lib/validators/book"
import { parseApiError } from "@/lib/api/client"
import type { Book } from "@/types/book"

interface BookFormProps {
  mode: "create" | "edit"
  book?: Book
  onSuccess?: () => void
  onCancel?: () => void
}

export function BookForm({ mode, book, onSuccess, onCancel }: BookFormProps) {
  const createBook = useCreateBook()
  const updateBook = useUpdateBook()

  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<BookCreateInput>({
    resolver: zodResolver(bookCreateSchema),
    defaultValues:
      mode === "edit" && book
        ? {
            title: book.title,
            author: book.author,
            isbn: book.isbn,
            total_quantity: book.total_quantity,
          }
        : {
            title: "",
            author: "",
            isbn: "",
            total_quantity: 1,
          },
  })

  useEffect(() => {
    if (mode === "edit" && book) {
      reset({
        title: book.title,
        author: book.author,
        isbn: book.isbn,
        total_quantity: book.total_quantity,
      })
    }
  }, [mode, book, reset])

  const onSubmit = async (data: BookCreateInput) => {
    try {
      if (mode === "create") {
        await createBook.mutateAsync(data)
      } else if (book) {
        // Only send changed fields
        const changed: Record<string, unknown> = {}
        if (data.title !== book.title) changed.title = data.title
        if (data.author !== book.author) changed.author = data.author
        if (data.isbn !== book.isbn) changed.isbn = data.isbn
        if (data.total_quantity !== book.total_quantity)
          changed.total_quantity = data.total_quantity

        if (Object.keys(changed).length === 0) {
          toast.info("No changes to save")
          onSuccess?.()
          return
        }

        await updateBook.mutateAsync({ id: book.id, data: changed })
      }
      onSuccess?.()
    } catch (error) {
      if (axios.isAxiosError(error)) {
        const status = error.response?.status

        if (status === 409 && mode === "create") {
          toast.error("A book with this ISBN already exists")
          return
        }

        if (status === 422) {
          const parsed = parseApiError(error)
          if (parsed.fieldErrors) {
            for (const fieldError of parsed.fieldErrors) {
              const fieldName = fieldError.field as keyof BookCreateInput
              setError(fieldName, { message: fieldError.message })
            }
          } else {
            toast.error(parsed.message)
          }
          return
        }
      }

      const parsed = parseApiError(error)
      toast.error(parsed.message)
    }
  }

  const isPending = createBook.isPending || updateBook.isPending

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="title">Title</Label>
        <Input
          id="title"
          placeholder="Enter book title"
          aria-invalid={!!errors.title}
          {...register("title")}
        />
        {errors.title && (
          <p className="text-sm text-destructive">{errors.title.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="author">Author</Label>
        <Input
          id="author"
          placeholder="Enter author name"
          aria-invalid={!!errors.author}
          {...register("author")}
        />
        {errors.author && (
          <p className="text-sm text-destructive">{errors.author.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="isbn">ISBN (13 digits)</Label>
        <Input
          id="isbn"
          placeholder="Enter 13-digit ISBN"
          aria-invalid={!!errors.isbn}
          {...register("isbn")}
        />
        {errors.isbn && (
          <p className="text-sm text-destructive">{errors.isbn.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="total_quantity">Total Quantity</Label>
        <Input
          id="total_quantity"
          type="number"
          min={1}
          max={10000}
          aria-invalid={!!errors.total_quantity}
          {...register("total_quantity", { valueAsNumber: true })}
        />
        {errors.total_quantity && (
          <p className="text-sm text-destructive">
            {errors.total_quantity.message}
          </p>
        )}
      </div>

      <div className="flex justify-end gap-2 pt-2">
        {onCancel && (
          <Button type="button" variant="outline" onClick={onCancel}>
            Cancel
          </Button>
        )}
        <Button type="submit" disabled={isPending || isSubmitting}>
          {isPending
            ? mode === "create"
              ? "Creating..."
              : "Saving..."
            : mode === "create"
              ? "Create Book"
              : "Save Changes"}
        </Button>
      </div>
    </form>
  )
}
