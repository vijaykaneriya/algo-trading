import type { OrderSide, OrderStatus, OrderType } from '@features/dashboard/models/broker.model';

export type ExecutionPhase = 'CREATED' | 'VALIDATING' | 'SUBMITTING' | 'MONITORING' | 'COMPLETED';

/**
 * Verified against `backend/src/api/v1/schemas/execution.py`'s
 * `ExecutionResultResponse` — sourced from `GET /execution/orders`
 * (list-scan for best-effort enrichment) or `GET /execution/{trade_id}`
 * (a direct recheck once a `trade_id` is known). Both return the exact
 * same shape. In-memory only — never persisted, may be gone after a
 * backend restart even for an order that's real in `/orders/history`.
 * No `exchange_order_id`, no latency field, no `decision_id`, no
 * `risk_profile` — confirmed absent anywhere in this schema or the
 * domain entity behind it.
 */
export interface RawExecutionDetail {
  execution_id: string;
  trade_id: string | null;
  broker_order_id: string;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  quantity: number;
  status: OrderStatus;
  phase: ExecutionPhase;
  average_price: number | null;
  filled_quantity: number;
  remaining_quantity: number;
  submitted_at: string | null;
  accepted_at: string | null;
  completed_at: string | null;
  retry_count: number;
  broker_messages: string[];
  error_message: string | null;
  rejection_reason: string | null;
}

export interface ExecutionDetail {
  executionId: string;
  tradeId: string | null;
  brokerOrderId: string;
  symbol: string;
  side: OrderSide;
  orderType: OrderType;
  quantity: number;
  status: OrderStatus;
  phase: ExecutionPhase;
  averagePrice: number | null;
  filledQuantity: number;
  remainingQuantity: number;
  submittedAt: Date | null;
  acceptedAt: Date | null;
  completedAt: Date | null;
  retryCount: number;
  brokerMessages: string[];
  errorMessage: string | null;
  rejectionReason: string | null;
}

/** `GET execution/orders` and `GET execution/history?limit=` both return this exact shape. */
export interface RawExecutionHistoryResponse {
  count: number;
  history: RawExecutionDetail[];
}

export function toExecutionDetail(raw: RawExecutionDetail): ExecutionDetail {
  return {
    executionId: raw.execution_id,
    tradeId: raw.trade_id,
    brokerOrderId: raw.broker_order_id,
    symbol: raw.symbol,
    side: raw.side,
    orderType: raw.order_type,
    quantity: raw.quantity,
    status: raw.status,
    phase: raw.phase,
    averagePrice: raw.average_price,
    filledQuantity: raw.filled_quantity,
    remainingQuantity: raw.remaining_quantity,
    submittedAt: raw.submitted_at ? new Date(raw.submitted_at) : null,
    acceptedAt: raw.accepted_at ? new Date(raw.accepted_at) : null,
    completedAt: raw.completed_at ? new Date(raw.completed_at) : null,
    retryCount: raw.retry_count,
    brokerMessages: raw.broker_messages,
    errorMessage: raw.error_message,
    rejectionReason: raw.rejection_reason,
  };
}
