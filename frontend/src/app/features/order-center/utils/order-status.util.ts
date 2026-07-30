import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { OrderStatus } from '@features/dashboard/models/broker.model';

/** Statuses where `POST /execution/cancel` might plausibly succeed — a UX nicety, not an authority boundary. The backend can still reject a cancel (400) even for one of these; the frontend never assumes otherwise. */
const CANCELLABLE_STATUSES = new Set<OrderStatus>(['PENDING', 'SUBMITTED', 'OPEN', 'ACCEPTED', 'PARTIALLY_FILLED']);

export function isCancellable(status: OrderStatus): boolean {
  return CANCELLABLE_STATUSES.has(status);
}

const TONE_BY_STATUS: Record<OrderStatus, StatusTone> = {
  PENDING: 'info',
  SUBMITTED: 'info',
  OPEN: 'info',
  ACCEPTED: 'info',
  PARTIALLY_FILLED: 'warning',
  FILLED: 'success',
  CANCELLED: 'neutral',
  REJECTED: 'danger',
  FAILED: 'danger',
  TIMEOUT: 'danger',
};

export function toneForOrderStatus(status: OrderStatus): StatusTone {
  return TONE_BY_STATUS[status];
}

/**
 * Per-summary-card status buckets — same "bucket a real enum with a
 * Set<T>" idea as `dashboard.service.ts`'s PENDING_ORDER_STATUSES/etc.,
 * but with OMC's own finer per-card buckets rather than reusing
 * Dashboard's coarser 3-bucket scheme verbatim (the spec wants Accepted/
 * Submitted/Partially Filled broken out as separate cards).
 * `ACCEPTED` and `OPEN` are combined for the "Accepted" card — `OPEN` is
 * a legacy synonym per `domain/entities/order.py`'s own docstring.
 */
export const ACCEPTED_STATUSES = new Set<OrderStatus>(['ACCEPTED', 'OPEN']);
