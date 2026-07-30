/**
 * Client-derived from real `Wallet` fields (`GET broker/wallet`) — no
 * distinct "Free Margin"/"Margin %" field exists on the backend.
 * `usedMarginPercent` is "CURRENT utilization" (`blocked_margin / net_worth * 100`,
 * mirroring `backend/src/services/risk_rules/margin_rules.py`'s own
 * formula minus its `+ cost` term) — distinct from the backend's own
 * "PROJECTED utilization after this specific trade" concept, which only
 * exists transiently inside `POST /risk/validate`. Don't conflate the labels.
 */
export interface MarginUtilization {
  availableMargin: number;
  blockedMargin: number;
  netWorth: number;
  /** null when netWorth is 0 — never Infinity/NaN. */
  usedMarginPercent: number | null;
}
