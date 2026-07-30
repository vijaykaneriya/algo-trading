import type { OrderStatus } from '@features/dashboard/models/broker.model';

/** `symbol` is the one real server-side filter param `/orders/history` supports — `status`/`search` are client-only, filtered over whatever's already loaded. */
export interface OrderFilters {
  symbol: string;
  status: OrderStatus | null;
  search: string;
}

export function emptyOrderFilters(): OrderFilters {
  return { symbol: '', status: null, search: '' };
}
