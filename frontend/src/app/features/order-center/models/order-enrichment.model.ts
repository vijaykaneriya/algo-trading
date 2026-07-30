import type { ExecutionDetail } from '@features/order-center/models/execution-detail.model';

/**
 * Best-effort correlation between the DB-persisted `/orders/history` row
 * (no `trade_id` field — `OrderModel` was confirmed to have none) and
 * the in-memory `/execution/*` system, matched on the one field both
 * genuinely share: `broker_order_id` (`ExecutionResult.broker_order_id`
 * is literally `order.order_id`, the same value written into
 * `OrderModel.broker_order_id`). This is an EXACT field match, not a
 * heuristic time-window guess like Decision Center's Risk/Execution
 * correlation — stronger, but still disclosed as best-effort, since the
 * source (`/execution/orders`) is in-memory-only and may simply not have
 * the row anymore (backend restart, or the order predates the current process).
 */
export type EnrichmentMatchType = 'exact-broker-order-id' | 'not-found' | 'not-attempted';

export interface OrderEnrichment {
  matchType: EnrichmentMatchType;
  detail: ExecutionDetail | null;
}

export function notAttemptedEnrichment(): OrderEnrichment {
  return { matchType: 'not-attempted', detail: null };
}
