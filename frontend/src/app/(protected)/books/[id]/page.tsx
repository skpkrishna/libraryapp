"use client";

import { use } from "react";
import { BookDetailView } from "@/components/books/BookDetailView";

interface BookDetailPageProps {
  params: Promise<{ id: string }>;
}

export default function BookDetailPage({ params }: BookDetailPageProps) {
  const { id } = use(params);

  return <BookDetailView bookId={id} />;
}
