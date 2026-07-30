/**
 * 4 states, not Decision Center's 2 — a new, feature-local union (not an
 * edit to `decision-center/models/decision-summary.model.ts`'s
 * `SummaryCardState`). `'not-applicable'` is distinct from `'unavailable'`:
 * it means the concept structurally doesn't exist for this platform
 * (Long/Short exposure on a long-only options engine, Sector exposure on
 * a single-underlying platform) — it will NEVER populate, unlike
 * `'unavailable'` which describes a genuine backend gap that could close
 * later. See this feature's README "Known data gaps" for which card is which.
 */
export type RiskCardState = 'real' | 'real-derived' | 'unavailable' | 'not-applicable';

export interface RiskSummaryMetrics {
  violationsCount: number;
}
