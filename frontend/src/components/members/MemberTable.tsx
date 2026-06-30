"use client"

import { useRouter } from "next/navigation"

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Pagination } from "@/components/shared/Pagination"
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton"
import { formatCurrency } from "@/lib/utils/format"
import type { Member } from "@/types/member"

export interface MemberListItem extends Member {
  active_borrows_count?: number
  outstanding_fines?: number
}

interface MemberTableProps {
  members: MemberListItem[]
  totalCount: number
  page: number
  pageSize: number
  isLoading: boolean
  onPageChange: (page: number) => void
  onPageSizeChange: (size: number) => void
}

export function MemberTable({
  members,
  totalCount,
  page,
  pageSize,
  isLoading,
  onPageChange,
  onPageSizeChange,
}: MemberTableProps) {
  const router = useRouter()

  if (isLoading) {
    return <LoadingSkeleton variant="table" count={5} />
  }

  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize))

  return (
    <div className="space-y-4">
      <div className="rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Email</TableHead>
              <TableHead>Active Borrows</TableHead>
              <TableHead>Outstanding Fines</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {members.length === 0 ? (
              <TableRow>
                <TableCell colSpan={4} className="text-center text-muted-foreground py-8">
                  No members found
                </TableCell>
              </TableRow>
            ) : (
              members.map((member) => (
                <TableRow
                  key={member.id}
                  className="cursor-pointer hover:bg-muted/50"
                  onClick={() => router.push(`/members/${member.id}`)}
                  role="link"
                  aria-label={`View details for ${member.name}`}
                >
                  <TableCell className="font-medium">{member.name}</TableCell>
                  <TableCell>{member.email}</TableCell>
                  <TableCell>{member.active_borrows_count ?? "—"}</TableCell>
                  <TableCell>
                    {member.outstanding_fines != null
                      ? formatCurrency(member.outstanding_fines)
                      : "—"}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      <Pagination
        currentPage={page}
        totalPages={totalPages}
        pageSize={pageSize}
        onPageChange={onPageChange}
        onPageSizeChange={onPageSizeChange}
      />
    </div>
  )
}
