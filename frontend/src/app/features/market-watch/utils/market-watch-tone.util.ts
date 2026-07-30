import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { BadgeVariant } from '@shared/components/badge/badge.component';
import type { InstrumentStatus } from '@features/market-watch/models/instrument.model';
import type { MarketSession } from '@features/dashboard/models/market-status.model';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

export function toneToBadgeVariant(tone: StatusTone): BadgeVariant {
  return VARIANT_BY_TONE[tone];
}

export function toneForInstrumentStatus(status: InstrumentStatus): StatusTone {
  switch (status) {
    case 'active':
      return 'success';
    case 'inactive':
      return 'warning';
    case 'expired':
      return 'neutral';
  }
}

/** `null` means "no change data available" (see Instrument's docstring on data gaps) — distinct from an actual zero change. */
export function toneForPriceChange(change: number | null): StatusTone {
  if (change === null) return 'neutral';
  if (change > 0) return 'success';
  if (change < 0) return 'danger';
  return 'neutral';
}

/**
 * The spec's own requested vocabulary for market status: Open/Closed/
 * Pre-open/Post-market/Holiday/Unknown. `MarketSession` (backend, 7
 * wall-clock-derived states via `GET context/session`) maps down to
 * this — "Holiday" is never produced since no holiday calendar exists
 * backend-side (see this feature's README), not fabricated.
 */
export type MarketWatchStatus = 'open' | 'closed' | 'pre-open' | 'post-market' | 'holiday' | 'unknown';

const LABEL_BY_STATUS: Record<MarketWatchStatus, string> = {
  open: 'Market Open',
  closed: 'Market Closed',
  'pre-open': 'Pre-Open',
  'post-market': 'Post-Market',
  holiday: 'Holiday',
  unknown: 'Unknown',
};

const TONE_BY_STATUS: Record<MarketWatchStatus, StatusTone> = {
  open: 'success',
  closed: 'neutral',
  'pre-open': 'info',
  'post-market': 'info',
  holiday: 'neutral',
  unknown: 'neutral',
};

export function marketWatchStatus(session: MarketSession | null | undefined): MarketWatchStatus {
  switch (session) {
    case 'OPENING':
    case 'MORNING':
    case 'MID_SESSION':
    case 'AFTERNOON':
    case 'CLOSING':
      return 'open';
    case 'PRE_OPEN':
      return 'pre-open';
    case 'POST_MARKET':
      return 'post-market';
    default:
      return 'unknown';
  }
}

export function labelForMarketWatchStatus(status: MarketWatchStatus): string {
  return LABEL_BY_STATUS[status];
}

export function toneForMarketWatchStatus(status: MarketWatchStatus): StatusTone {
  return TONE_BY_STATUS[status];
}
