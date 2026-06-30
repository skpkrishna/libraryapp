export interface Book {
  id: string;
  title: string;
  author: string;
  isbn: string;
  total_quantity: number;
  available_quantity: number;
  created_at: string;
  updated_at: string;
}

export interface BookCreate {
  title: string;
  author: string;
  isbn: string;
  total_quantity: number;
}

export interface BookUpdate {
  title?: string;
  author?: string;
  isbn?: string;
  total_quantity?: number;
}

export interface PaginatedBooks {
  items: Book[];
  total_count: number;
  page: number;
  page_size: number;
}
