import type { OrderSide, OrderStatus } from '@features/dashboard/models/broker.model';

/**
 * Verified against `backend/src/api/v1/schemas/database.py`'s
 * `OrderHistoryResponse` (`GET /orders/history`) — real, DB-persisted
 * Postgres rows, the first stable ID across all three `*-center`
 * features built in this app. `OrderSide`/`OrderStatus` reused from
 * `dashboard/models/broker.model.ts`, not redefined — same backend enums.
 *
 * **Confirmed schema under-serialization**: the underlying `OrderModel`
 * table also stores `order_type`, `strategy_name`, `limit_price`,
 * `filled_quantity`, `filled_at`, `rejection_reason` — none of them
 * reach this response. This is a response-schema gap, not missing data;
 * do not fabricate these fields client-side. They become real again in
 * the Execution tab if best-effort enrichment matches, since
 * `ExecutionResultResponse` does carry them (see `execution-detail.model.ts`).
 */
export interface RawOrder {
  id: string;
  broker_order_id: string;
  symbol: string;
  side: OrderSide;
  status: OrderStatus;
  quantity: number;
  filled_price: number | null;
  placed_at: string;
}

export interface Order {
  id: string;
  brokerOrderId: string;
  symbol: string;
  side: OrderSide;
  status: OrderStatus;
  quantity: number;
  filledPrice: number | null;
  placedAt: Date;
}

export function toOrder(raw: RawOrder): Order {
  return {
    id: raw.id,
    brokerOrderId: raw.broker_order_id,
    symbol: raw.symbol,
    side: raw.side,
    status: raw.status,
    quantity: raw.quantity,
    filledPrice: raw.filled_price,
    placedAt: new Date(raw.placed_at),
  };
}
