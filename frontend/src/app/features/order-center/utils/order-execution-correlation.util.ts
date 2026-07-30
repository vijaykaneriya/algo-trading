import type { Order } from '@features/order-center/models/order.model';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';
import type { ExecutionDetail } from '@features/order-center/models/execution-detail.model';

/**
 * Exact `broker_order_id` match against the full, unbounded
 * `/execution/orders` set — see `order-enrichment.model.ts` for why
 * this is an exact field match, not a heuristic, and why it's still
 * disclosed as best-effort (the source is in-memory-only).
 */
export function findByBrokerOrderId(order: Order, executions: ExecutionDetail[]): OrderEnrichment {
  const match = executions.find((e) => e.brokerOrderId === order.brokerOrderId);
  return match ? { matchType: 'exact-broker-order-id', detail: match } : { matchType: 'not-found', detail: null };
}
