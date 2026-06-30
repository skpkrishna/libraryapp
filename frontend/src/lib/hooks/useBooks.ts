"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { useApiClient } from "@/lib/auth/useAuth";
import {
  getBooks,
  getBook,
  createBook,
  updateBook,
  deleteBook,
} from "@/lib/api/book-service";
import type { BookCreate, BookUpdate } from "@/types/book";

/**
 * Fetches a paginated list of books.
 */
export function useBooks(params: { page: number; pageSize: number }) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["books", params.page, params.pageSize],
    queryFn: () =>
      getBooks(apiClient, { page: params.page, page_size: params.pageSize }),
    staleTime: 30 * 1000, // 30 seconds
  });
}

/**
 * Fetches a single book by ID.
 * Only enabled when id is truthy.
 */
export function useBook(id: string) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["books", id],
    queryFn: () => getBook(apiClient, id),
    enabled: !!id,
    staleTime: 30 * 1000,
  });
}

/**
 * Mutation hook for creating a new book.
 * Invalidates the books list cache on success.
 */
export function useCreateBook() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: BookCreate) => createBook(apiClient, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["books"] });
      toast.success("Book created successfully");
    },
  });
}

/**
 * Mutation hook for updating an existing book.
 * Invalidates both the books list and the specific book cache on success.
 */
export function useUpdateBook() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: BookUpdate }) =>
      updateBook(apiClient, id, data),
    onSuccess: (_result, variables) => {
      queryClient.invalidateQueries({ queryKey: ["books"] });
      queryClient.invalidateQueries({ queryKey: ["books", variables.id] });
      toast.success("Book updated successfully");
    },
  });
}

/**
 * Mutation hook for deleting a book.
 * Invalidates the books list cache on success.
 */
export function useDeleteBook() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteBook(apiClient, id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["books"] });
      toast.success("Book deleted successfully");
    },
  });
}
