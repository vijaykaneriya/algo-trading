/**
 * 3-state, feature-local union — not shared with Decision Center's
 * 2-state `SummaryCardState` or Risk Center's 4-state `RiskCardState`.
 * OMC has no "structurally not-applicable" concept the way Risk
 * Center's Long/Short or Sector exposure did — every gap here (Queued,
 * Expired, average latencies, etc.) is a genuine backend gap, not a
 * structural non-concept.
 */
export type OrderCardState = 'real' | 'real-derived' | 'unavailable';
