import type { Decision } from '@features/decision-center/models/decision.model';
import { emptyDecisionSummaryMetrics, type DecisionSummaryMetrics } from '@features/decision-center/models/decision-summary.model';

/**
 * Pure aggregation over whatever `Decision[]` history is currently loaded
 * — never over anything the backend doesn't actually return. See
 * `decision-summary.model.ts` for why lifetime/latency/queue/health
 * fields don't exist here at all.
 */
export function computeSummary(history: Decision[]): DecisionSummaryMetrics {
  if (history.length === 0) {
    return emptyDecisionSummaryMetrics();
  }

  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const startOfTodayMs = startOfToday.getTime();

  let todaysDecisions = 0;
  let approvedCount = 0;
  let rejectedCount = 0;
  let waitHoldCount = 0;
  let confidenceSum = 0;

  for (const decision of history) {
    if (decision.decisionTimestamp.getTime() >= startOfTodayMs) {
      todaysDecisions += 1;
    }
    if (decision.status === 'APPROVED') {
      approvedCount += 1;
    } else if (decision.status === 'REJECTED') {
      rejectedCount += 1;
    } else {
      waitHoldCount += 1;
    }
    confidenceSum += decision.confidenceScore;
  }

  const approvalDecided = approvedCount + rejectedCount;

  return {
    sampleSize: history.length,
    todaysDecisions,
    approvedCount,
    rejectedCount,
    waitHoldCount,
    approvalRatePercent: approvalDecided > 0 ? (approvedCount / approvalDecided) * 100 : null,
    avgConfidenceScore: confidenceSum / history.length,
  };
}
