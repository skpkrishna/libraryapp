import { AxiosInstance } from 'axios';
import { Member, MemberDetail, MemberCreate, PaginatedMembers } from '@/types/member';
import { PaginationParams } from '@/types/api';

/**
 * Fetches a paginated list of members.
 */
export async function getMembers(
  client: AxiosInstance,
  params: PaginationParams
): Promise<PaginatedMembers> {
  const response = await client.get<PaginatedMembers>('/api/v1/members', {
    params: { page: params.page, page_size: params.page_size },
  });
  return response.data;
}

/**
 * Fetches detailed information for a single member.
 */
export async function getMember(
  client: AxiosInstance,
  memberId: string
): Promise<MemberDetail> {
  const response = await client.get<MemberDetail>(
    `/api/v1/members/${memberId}`
  );
  return response.data;
}

/**
 * Creates a new member.
 */
export async function createMember(
  client: AxiosInstance,
  data: MemberCreate
): Promise<Member> {
  const response = await client.post<Member>('/api/v1/members/', data);
  return response.data;
}
