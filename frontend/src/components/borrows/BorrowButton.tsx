"use client";

import { useState } from "react";
import axios from "axios";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { useAuth } from "@/lib/auth/useAuth";
import { useCreateBorrow } from "@/lib/hooks/useBorrows";
import { useMembers } from "@/lib/hooks/useMembers";

interface BorrowButtonProps {
  bookId: string;
  disabled?: boolean;
}

export function BorrowButton({ bookId, disabled }: BorrowButtonProps) {
  const { user } = useAuth();
  const createBorrow = useCreateBorrow();
  const isPending = createBorrow.isPending;
  const [showMemberDialog, setShowMemberDialog] = useState(false);

  const isStaffOrAdmin = user?.role === "staff" || user?.role === "admin";

  const handleBorrow = (memberId?: string) => {
    const payload: { book_id: string; member_id?: string } = { book_id: bookId };
    if (memberId) {
      payload.member_id = memberId;
    }
    createBorrow.mutate(
      payload as any,
      {
        onSuccess: () => {
          setShowMemberDialog(false);
        },
        onError: (error) => {
          if (axios.isAxiosError(error)) {
            const status = error.response?.status;
            switch (status) {
              case 409:
                toast.error("Book is unavailable or already borrowed");
                break;
              case 403:
                toast.error("Cannot borrow: borrow limit reached or outstanding fines");
                break;
              case 503:
                toast.error("Service is busy. Please try again shortly.");
                break;
              default:
                if (!status || status < 500) {
                  toast.error("Failed to borrow book. Please try again.");
                }
                break;
            }
          } else {
            toast.error("Failed to borrow book. Please try again.");
          }
        },
      }
    );
  };

  const handleClick = () => {
    if (isStaffOrAdmin) {
      setShowMemberDialog(true);
    } else {
      handleBorrow();
    }
  };

  return (
    <>
      <Button
        onClick={handleClick}
        disabled={disabled || isPending}
        aria-label="Borrow this book"
      >
        {isPending ? "Borrowing..." : "Borrow"}
      </Button>

      {isStaffOrAdmin && (
        <MemberSelectDialog
          open={showMemberDialog}
          onOpenChange={setShowMemberDialog}
          onSelect={(memberId) => handleBorrow(memberId)}
          isPending={isPending}
        />
      )}
    </>
  );
}

function MemberSelectDialog({
  open,
  onOpenChange,
  onSelect,
  isPending,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSelect: (memberId: string) => void;
  isPending: boolean;
}) {
  const { data, isLoading } = useMembers({ page: 1, pageSize: 50 });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Select Member</DialogTitle>
          <DialogDescription>
            Choose a member to borrow this book for
          </DialogDescription>
        </DialogHeader>
        <div className="max-h-64 overflow-y-auto space-y-1">
          {isLoading && <p className="text-sm text-muted-foreground p-2">Loading members...</p>}
          {data?.items.map((member) => (
            <Button
              key={member.id}
              variant="ghost"
              className="w-full justify-start"
              onClick={() => onSelect(member.id)}
              disabled={isPending}
            >
              <span className="font-medium">{member.name}</span>
              <span className="ml-2 text-muted-foreground text-xs">{member.email}</span>
            </Button>
          ))}
          {data && data.items.length === 0 && (
            <p className="text-sm text-muted-foreground p-2">No members found. Create a member first.</p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
