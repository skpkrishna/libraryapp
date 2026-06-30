"use client";

import axios from "axios";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useReturnBorrow } from "@/lib/hooks/useBorrows";

interface ReturnButtonProps {
  borrowId: string;
  disabled?: boolean;
}

export function ReturnButton({ borrowId, disabled }: ReturnButtonProps) {
  const returnBorrow = useReturnBorrow();
  const isPending = returnBorrow.isPending;

  const handleReturn = () => {
    returnBorrow.mutate(borrowId, {
      onError: (error) => {
        if (axios.isAxiosError(error)) {
          const status = error.response?.status;
          switch (status) {
            case 400:
              toast.error("This book has already been returned");
              break;
            case 403:
              toast.error(
                "You are not authorized to return this borrow record"
              );
              break;
            default:
              // 5xx errors are already handled by the Axios interceptor
              if (!status || status < 500) {
                toast.error("Failed to return book. Please try again.");
              }
              break;
          }
        } else {
          toast.error("Failed to return book. Please try again.");
        }
      },
    });
  };

  return (
    <Button
      variant="outline"
      onClick={handleReturn}
      disabled={disabled || isPending}
      aria-label="Return this book"
    >
      {isPending ? "Returning..." : "Return"}
    </Button>
  );
}
