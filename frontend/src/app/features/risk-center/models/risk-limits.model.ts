/**
 * Verified against `backend/src/api/v1/routes/risk.py::get_limits()` and
 * `schemas/risk.py`'s `RiskLimitsResponse`. `GET /risk/limits` returns
 * EITHER the full object OR the literal `{"limits": null}` — the second
 * case is real and happens on every fresh backend restart, before the
 * first `POST /risk/validate` call has ever run. `toRiskLimitsSnapshot()`
 * below MUST branch on this or the UI throws exactly when an operator
 * first loads the page after a restart.
 */
export interface RawRiskLimits {
  remaining_daily_loss: number;
  remaining_daily_trades: number;
  remaining_open_positions: number;
  remaining_margin: number;
  portfolio_exposure_percent: number;
  consecutive_losses: number;
  consecutive_wins: number;
  is_stale: boolean;
  snapshot_timestamp: string | null;
}

export type RawRiskLimitsResponse = RawRiskLimits | { limits: null };

export interface RiskLimitsSnapshot {
  remainingDailyLoss: number;
  remainingDailyTrades: number;
  remainingOpenPositions: number;
  remainingMargin: number;
  /** Genuinely backend-computed (`RiskManager._portfolio_exposure_percent`) — not the client-aggregated exposure figures in `risk-exposure.model.ts`. Do not conflate the two. */
  portfolioExposurePercent: number;
  consecutiveLosses: number;
  consecutiveWins: number;
  isStale: boolean;
  snapshotTimestamp: Date | null;
}

export function toRiskLimitsSnapshot(raw: RawRiskLimitsResponse): RiskLimitsSnapshot | null {
  if ('limits' in raw) {
    return null;
  }
  return {
    remainingDailyLoss: raw.remaining_daily_loss,
    remainingDailyTrades: raw.remaining_daily_trades,
    remainingOpenPositions: raw.remaining_open_positions,
    remainingMargin: raw.remaining_margin,
    portfolioExposurePercent: raw.portfolio_exposure_percent,
    consecutiveLosses: raw.consecutive_losses,
    consecutiveWins: raw.consecutive_wins,
    isStale: raw.is_stale,
    snapshotTimestamp: raw.snapshot_timestamp ? new Date(raw.snapshot_timestamp) : null,
  };
}
