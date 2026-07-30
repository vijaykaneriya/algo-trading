/**
 * Verified against `backend/src/api/v1/schemas/execution.py`. Unlike
 * `RiskDecisionResponse`, this carries a real `symbol` field, so
 * `decision-correlation.util.ts` can match on symbol + a time window here
 * — a meaningfully stronger heuristic than the Risk tab's time-only match,
 * though still not an authoritative link (no shared ID exists with
 * `Decision` either). There is no "queue position" or "broker
 * availability" concept anywhere in this shape — those spec fields stay
 * honest-empty even when a match is found.
 */
export type OrderSide = 'BUY' | 'SELL';
export type OrderType = 'MARKET' | 'LIMIT' | 'SL' | 'SL-M';
export type OrderStatus = 'PENDING' | 'OPEN' | 'FILLED' | 'PARTIALLY_FILLED' | 'CANCELLED' | 'REJECTED';
export type ExecutionPhase = 'CREATED' | 'VALIDATING' | 'SUBMITTING' | 'MONITORING' | 'COMPLETED';

export interface RawExecutionResult {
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

export interface RawExecutionHistoryResponse {
  count: number;
  history: RawExecutionResult[];
}

export interface ExecutionResult {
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

export function toExecutionResult(raw: RawExecutionResult): ExecutionResult {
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
