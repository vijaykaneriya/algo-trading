import { buildDecision } from '@features/decision-center/testing/decision.testing';
import { computeSummary } from '@features/decision-center/utils/decision-summary.util';

describe('decision-summary.util', () => {
  it('returns empty metrics for an empty history', () => {
    const summary = computeSummary([]);
    expect(summary.sampleSize).toBe(0);
    expect(summary.approvalRatePercent).toBeNull();
    expect(summary.avgConfidenceScore).toBeNull();
  });

  it('counts statuses and computes approval rate / avg confidence over the sample', () => {
    const history = [
      buildDecision({ status: 'APPROVED', confidenceScore: 0.8 }),
      buildDecision({ status: 'APPROVED', confidenceScore: 0.6 }),
      buildDecision({ status: 'REJECTED', confidenceScore: 0.2 }),
      buildDecision({ status: 'WAIT', confidenceScore: 0.4 }),
      buildDecision({ status: 'HOLD', confidenceScore: 0.5 }),
    ];

    const summary = computeSummary(history);

    expect(summary.sampleSize).toBe(5);
    expect(summary.approvedCount).toBe(2);
    expect(summary.rejectedCount).toBe(1);
    expect(summary.waitHoldCount).toBe(2);
    expect(summary.approvalRatePercent).toBeCloseTo((2 / 3) * 100);
    expect(summary.avgConfidenceScore).toBeCloseTo((0.8 + 0.6 + 0.2 + 0.4 + 0.5) / 5);
  });

  it('counts a decision as "today" when its timestamp is on the current local calendar day', () => {
    const now = new Date();
    now.setHours(12, 0, 0, 0);
    const yesterday = new Date(now);
    yesterday.setDate(yesterday.getDate() - 1);

    const history = [buildDecision({ decisionTimestamp: now }), buildDecision({ decisionTimestamp: yesterday })];

    const summary = computeSummary(history);

    expect(summary.todaysDecisions).toBe(1);
  });
});
