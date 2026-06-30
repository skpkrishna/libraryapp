export interface Member {
  id: string;
  name: string;
  email: string;
  created_at: string;
  updated_at: string;
}

export interface MemberDetail {
  id: string;
  name: string;
  email: string;
  active_borrows_count: number;
  total_outstanding_fines: number;
  created_at: string;
  updated_at: string;
}

export interface MemberCreate {
  name: string;
  email: string;
}

export interface PaginatedMembers {
  items: Member[];
  total_count: number;
  page: number;
  page_size: number;
}
