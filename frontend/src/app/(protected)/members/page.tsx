"use client"

import { useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog"
import { RouteGuard } from "@/components/auth/RouteGuard"
import { MemberTable } from "@/components/members/MemberTable"
import { MemberForm } from "@/components/members/MemberForm"
import { ErrorState } from "@/components/shared/ErrorState"
import { useMembers } from "@/lib/hooks/useMembers"
import { PlusIcon } from "lucide-react"

export default function MembersPage() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [formOpen, setFormOpen] = useState(false)

  const { data, isLoading, isError, error, refetch } = useMembers({
    page,
    pageSize,
  })

  const handleFormSuccess = () => {
    setFormOpen(false)
  }

  return (
    <RouteGuard allowedRoles={["staff", "admin"]}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold">Members</h1>
          <Button onClick={() => setFormOpen(true)}>
            <PlusIcon data-icon="inline-start" />
            Create Member
          </Button>
        </div>

        {isError ? (
          <ErrorState
            message={error?.message || "Failed to load members"}
            onRetry={() => refetch()}
          />
        ) : (
          <MemberTable
            members={data?.items ?? []}
            totalCount={data?.total_count ?? 0}
            page={page}
            pageSize={pageSize}
            isLoading={isLoading}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size)
              setPage(1)
            }}
          />
        )}
      </div>

      {/* Create Member Dialog */}
      <Dialog open={formOpen} onOpenChange={setFormOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Create Member</DialogTitle>
            <DialogDescription>
              Add a new member to the library system.
            </DialogDescription>
          </DialogHeader>
          <MemberForm
            onSuccess={handleFormSuccess}
            onCancel={() => setFormOpen(false)}
          />
        </DialogContent>
      </Dialog>
    </RouteGuard>
  )
}
