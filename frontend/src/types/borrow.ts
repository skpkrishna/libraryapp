export type BorrowStatus = "active" | "returned" | "overdue";

export interface BorrowRecord {
  id: string;
  book_id: string;
  member_id: string;
  borrow_date: string;
  due_date: string;
  return_date: string | null;
  fine_amount: number;
  status: BorrowStatus;
  created_at: string;
  updated_at: string;
}

export interface BorrowRequest {
  book_id: string;
  member_id?: string;
}

export interface PaginatedBorrows {
  items: BorrowRecord[];
  total_count: number;
  page: number;
  page_size: number;
}
