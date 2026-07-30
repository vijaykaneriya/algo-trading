import { toOrder } from '@features/order-center/models/order.model';
import type { Order, RawOrder } from '@features/order-center/models/order.model';
import { toExecutionDetail } from '@features/order-center/models/execution-detail.model';
import type { ExecutionDetail, RawExecutionDetail } from '@features/order-center/models/execution-detail.model';

/** Fixture builders for tests — every field defaults to a plausible value; pass `overrides` for what a specific test cares about. */

export function buildRawOrder(overrides: Partial<RawOrder> = {}): RawOrder {
  return {
    id: '1',
    broker_order_id: 'BRK-1',
    symbol: 'NIFTY-25JUL26-24000-CE',
    side: 'BUY',
    status: 'FILLED',
    quantity: 75,
    filled_price: 152.5,
    placed_at: '2026-07-25T09:20:00Z',
    ...overrides,
  };
}

export function buildOrder(overrides: Partial<Order> = {}): Order {
  return { ...toOrder(buildRawOrder()), ...overrides };
}

export function buildRawExecutionDetail(overrides: Partial<RawExecutionDetail> = {}): RawExecutionDetail {
  return {
    execution_id: 'exec-1',
    trade_id: 'trade-1',
    broker_order_id: 'BRK-1',
    symbol: 'NIFTY-25JUL26-24000-CE',
    side: 'BUY',
    order_type: 'MARKET',
    quantity: 75,
    status: 'FILLED',
    phase: 'COMPLETED',
    average_price: 152.5,
    filled_quantity: 75,
    remaining_quantity: 0,
    submitted_at: '2026-07-25T09:20:01Z',
    accepted_at: '2026-07-25T09:20:02Z',
    completed_at: '2026-07-25T09:20:05Z',
    retry_count: 0,
    broker_messages: [],
    error_message: null,
    rejection_reason: null,
    ...overrides,
  };
}

export function buildExecutionDetail(overrides: Partial<ExecutionDetail> = {}): ExecutionDetail {
  return { ...toExecutionDetail(buildRawExecutionDetail()), ...overrides };
}
