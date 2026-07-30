export interface PaginationRequest {
  page: number;
  pageSize: number;
}

export type SortDirection = 'asc' | 'desc';

export interface SortRequest {
  field: string;
  direction: SortDirection;
}

export interface FilterRequest {
  field: string;
  operator: 'eq' | 'ne' | 'gt' | 'gte' | 'lt' | 'lte' | 'contains' | 'in';
  value: unknown;
}
