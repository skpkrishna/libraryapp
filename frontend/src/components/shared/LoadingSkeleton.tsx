"use client"

import { Skeleton } from "@/components/ui/skeleton"

interface LoadingSkeletonProps {
  variant?: "card" | "table" | "detail" | "list"
  count?: number
}

function CardSkeleton() {
  return (
    <div className="rounded-lg border p-4 space-y-3">
      <Skeleton className="h-5 w-3/4" />
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-4 w-1/3" />
    </div>
  )
}

function TableRowSkeleton() {
  return (
    <div className="flex items-center gap-4 py-3 px-4 border-b">
      <Skeleton className="h-4 w-1/4" />
      <Skeleton className="h-4 w-1/4" />
      <Skeleton className="h-4 w-1/6" />
      <Skeleton className="h-4 w-1/6" />
      <Skeleton className="h-8 w-20" />
    </div>
  )
}

function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <Skeleton className="h-8 w-2/3" />
      <div className="space-y-3">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
        <Skeleton className="h-4 w-3/4" />
      </div>
      <div className="flex gap-2">
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-9 w-24" />
      </div>
    </div>
  )
}

function ListItemSkeleton() {
  return (
    <div className="flex items-center gap-3 py-2">
      <Skeleton className="h-4 w-full" />
    </div>
  )
}

export function LoadingSkeleton({
  variant = "card",
  count = 3,
}: LoadingSkeletonProps) {
  const items = Array.from({ length: count }, (_, i) => i)

  switch (variant) {
    case "card":
      return (
        <div
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
          aria-label="Loading content"
          role="status"
        >
          {items.map((i) => (
            <CardSkeleton key={i} />
          ))}
        </div>
      )
    case "table":
      return (
        <div
          className="divide-y rounded-lg border"
          aria-label="Loading table"
          role="status"
        >
          {/* Table header skeleton */}
          <div className="flex items-center gap-4 py-3 px-4 bg-muted/50">
            <Skeleton className="h-4 w-1/4" />
            <Skeleton className="h-4 w-1/4" />
            <Skeleton className="h-4 w-1/6" />
            <Skeleton className="h-4 w-1/6" />
            <Skeleton className="h-4 w-20" />
          </div>
          {items.map((i) => (
            <TableRowSkeleton key={i} />
          ))}
        </div>
      )
    case "detail":
      return (
        <div aria-label="Loading details" role="status">
          <DetailSkeleton />
        </div>
      )
    case "list":
      return (
        <div
          className="space-y-2"
          aria-label="Loading list"
          role="status"
        >
          {items.map((i) => (
            <ListItemSkeleton key={i} />
          ))}
        </div>
      )
  }
}
