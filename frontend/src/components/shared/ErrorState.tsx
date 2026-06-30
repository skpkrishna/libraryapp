"use client"

import { Button } from "@/components/ui/button"
import { AlertCircleIcon } from "lucide-react"

interface ErrorStateProps {
  message?: string
  onRetry?: () => void
}

export function ErrorState({
  message = "Something went wrong",
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      className="flex w-full flex-col items-center justify-center gap-4 py-12 text-center"
      role="alert"
    >
      <AlertCircleIcon
        className="size-12 text-destructive"
        aria-hidden="true"
      />
      <p className="text-sm text-muted-foreground">{message}</p>
      {onRetry && (
        <Button
          variant="outline"
          onClick={onRetry}
          aria-label="Try again"
        >
          Try Again
        </Button>
      )}
    </div>
  )
}
