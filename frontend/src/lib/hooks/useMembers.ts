"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { useApiClient } from "@/lib/auth/useAuth";
import {
  getMembers,
  getMember,
  createMember,
} from "@/lib/api/member-service";
import type { MemberCreate } from "@/types/member";

/**
 * Fetches a paginated list of members.
 */
export function useMembers(params: { page: number; pageSize: number }) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["members", params.page, params.pageSize],
    queryFn: () =>
      getMembers(apiClient, { page: params.page, page_size: params.pageSize }),
    staleTime: 30 * 1000,
  });
}

/**
 * Fetches detailed information for a single member.
 * Only enabled when id is truthy.
 */
export function useMember(id: string) {
  const apiClient = useApiClient();

  return useQuery({
    queryKey: ["members", id],
    queryFn: () => getMember(apiClient, id),
    enabled: !!id,
    staleTime: 30 * 1000,
  });
}

/**
 * Mutation hook for creating a new member.
 * Invalidates the members list cache on success.
 */
export function useCreateMember() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: MemberCreate) => createMember(apiClient, data),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["members"] });
      toast.success(`Member "${result.name}" created successfully`);
    },
  });
}
