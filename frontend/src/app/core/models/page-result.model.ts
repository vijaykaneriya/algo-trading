/** Paged response envelope — pairs with PaginationRequest in pagination.model.ts. */
export interface PageResult<T> {
  items: T[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}
