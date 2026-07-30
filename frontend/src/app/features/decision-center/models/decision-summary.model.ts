/**
 * The 10 summary cards the spec asks for split into two states: cards
 * backed by `DecisionSummaryMetrics` below are real numbers computed from
 * the bounded, volatile in-memory history the backend actually returns
 * ("real-but-approximate" — see this feature's README "Known data gaps").
 * There is deliberately no field here for lifetime totals, queue depth,
 * average latency, or engine health — those have no real source at any
 * sample size and are rendered by `DecisionSummaryCardsComponent` as
 * static `'unavailable'` cards with no backing signal at all.
 */
export type SummaryCardState = 'real-approx' | 'unavailable';

export interface DecisionSummaryMetrics {
  sampleSize: number;
  todaysDecisions: number;
  approvedCount: number;
  rejectedCount: number;
  waitHoldCount: number;
  approvalRatePercent: number | null;
  avgConfidenceScore: number | null;
}

export function emptyDecisionSummaryMetrics(): DecisionSummaryMetrics {
  return {
    sampleSize: 0,
    todaysDecisions: 0,
    approvedCount: 0,
    rejectedCount: 0,
    waitHoldCount: 0,
    approvalRatePercent: null,
    avgConfidenceScore: null,
  };
}
