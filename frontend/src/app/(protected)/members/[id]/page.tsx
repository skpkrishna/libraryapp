"use client"

import { useParams } from "next/navigation"
import Link from "next/link"

import { RouteGuard } from "@/components/auth/RouteGuard"
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton"
import { useMember } from "@/lib/hooks/useMembers"
import { formatCurrency, formatDate } from "@/lib/utils/format"
import { ArrowLeftIcon } from "lucide-react"

export default function MemberDetailPage() {
  const params = useParams()
  const memberId = params.id as string

  const { data: member, isLoading, isError } = useMember(memberId)

  return (
    <RouteGuard allowedRoles={["staff", "admin"]}>
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Link
            href="/members"
            className="inline-flex items-center justify-center size-8 rounded-lg hover:bg-muted"
            aria-label="Back to members list"
          >
            <ArrowLeftIcon className="size-4" />
          </Link>
          <h1 className="text-2xl font-bold">Member Details</h1>
        </div>

        {isLoading && <LoadingSkeleton variant="detail" />}

        {isError && (
          <div className="flex flex-col items-center gap-4 py-12 text-center">
            <p className="text-muted-foreground">Member not found</p>
            <Link
              href="/members"
              className="inline-flex items-center justify-center h-8 px-3 rounded-lg border border-border bg-background hover:bg-muted text-sm font-medium"
            >
              Back to Members
            </Link>
          </div>
        )}

        {member && (
          <div className="space-y-6">
            <div className="rounded-lg border p-6 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-sm text-muted-foreground">Name</p>
                  <p className="text-lg font-medium">{member.name}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Email</p>
                  <p className="text-lg font-medium">{member.email}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Active Borrows</p>
                  <p className="text-lg font-medium">{member.active_borrows_count}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Outstanding Fines</p>
                  <p className="text-lg font-medium">
                    {formatCurrency(member.total_outstanding_fines)}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Member Since</p>
                  <p className="text-lg font-medium">{formatDate(member.created_at)}</p>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </RouteGuard>
  )
}
