"use client"

import { useRouter } from "next/navigation"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { Book } from "@/types/book"

interface BookCardProps {
  book: Book
}

export function BookCard({ book }: BookCardProps) {
  const router = useRouter()

  return (
    <Card
      className="cursor-pointer transition-shadow hover:shadow-md"
      onClick={() => router.push(`/books/${book.id}`)}
      role="article"
      aria-label={`Book: ${book.title}`}
    >
      <CardHeader>
        <CardTitle className="line-clamp-2">{book.title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        <p className="text-sm text-muted-foreground">
          <span className="font-medium">Author:</span> {book.author}
        </p>
        <p className="text-sm text-muted-foreground">
          <span className="font-medium">ISBN:</span> {book.isbn}
        </p>
        <p className="text-sm">
          <span className="font-medium">Available:</span>{" "}
          <span
            className={
              book.available_quantity > 0
                ? "font-semibold text-green-600 dark:text-green-400"
                : "font-semibold text-muted-foreground"
            }
          >
            {book.available_quantity}
          </span>
        </p>
      </CardContent>
    </Card>
  )
}
