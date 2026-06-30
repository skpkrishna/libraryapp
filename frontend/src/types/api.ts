export interface ApiError {
  detail: string;
  status_code: number;
}

export interface ValidationError {
  detail: Array<{
    loc: (string | number)[];
    msg: string;
    type: string;
  }>;
}

export interface PaginationParams {
  page: number;
  page_size: number;
}
