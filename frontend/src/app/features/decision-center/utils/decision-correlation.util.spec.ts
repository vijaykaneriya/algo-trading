import { buildDecision, buildExecutionResult, buildRiskEvaluation } from '@features/decision-center/testing/decision.testing';
import { findExecutionCorrelation, findRiskCorrelation } from '@features/decision-center/utils/decision-correlation.util';

describe('decision-correlation.util', () => {
  const decisionTime = new Date('2026-07-25T10:00:00Z');

  describe('findRiskCorrelation', () => {
    it('returns not-attempted for a non-APPROVED decision', () => {
      const decision = buildDecision({ status: 'REJECTED', decisionTimestamp: decisionTime });
      const result = findRiskCorrelation(decision, [buildRiskEvaluation()], 10);
      expect(result.matchType).toBe('not-attempted');
      expect(result.result).toBeNull();
    });

    it('matches the nearest risk evaluation within the window', () => {
      const decision = buildDecision({ status: 'APPROVED', decisionTimestamp: decisionTime });
      const near = buildRiskEvaluation({ timestamp: new Date('2026-07-25T10:00:03Z'), riskScore: 0.1 });
      const far = buildRiskEvaluation({ timestamp: new Date('2026-07-25T10:00:08Z'), riskScore: 0.9 });
      const result = findRiskCorrelation(decision, [far, near], 10);
      expect(result.matchType).toBe('time-only');
      expect(result.result?.riskScore).toBe(0.1);
    });

    it('returns not-found when nothing falls within the window', () => {
      const decision = buildDecision({ status: 'APPROVED', decisionTimestamp: decisionTime });
      const outside = buildRiskEvaluation({ timestamp: new Date('2026-07-25T10:01:00Z') });
      const result = findRiskCorrelation(decision, [outside], 10);
      expect(result.matchType).toBe('not-found');
      expect(result.result).toBeNull();
    });
  });

  describe('findExecutionCorrelation', () => {
    it('returns not-attempted for a non-APPROVED decision', () => {
      const decision = buildDecision({ status: 'HOLD', decisionTimestamp: decisionTime });
      const result = findExecutionCorrelation(decision, [buildExecutionResult()], 30);
      expect(result.matchType).toBe('not-attempted');
    });

    it('matches by symbol and earliest submission within the window', () => {
      const decision = buildDecision({ status: 'APPROVED', decisionTimestamp: decisionTime, instrument: 'NIFTY-25JUL26-24000-CE' });
      const wrongSymbol = buildExecutionResult({ symbol: 'OTHER', submittedAt: new Date('2026-07-25T10:00:05Z') });
      const later = buildExecutionResult({ symbol: 'NIFTY-25JUL26-24000-CE', submittedAt: new Date('2026-07-25T10:00:20Z') });
      const earlier = buildExecutionResult({ symbol: 'NIFTY-25JUL26-24000-CE', submittedAt: new Date('2026-07-25T10:00:05Z') });
      const result = findExecutionCorrelation(decision, [wrongSymbol, later, earlier], 30);
      expect(result.matchType).toBe('symbol-and-window');
      expect(result.result?.submittedAt).toEqual(earlier.submittedAt);
    });

    it('ignores executions with no submittedAt and returns not-found otherwise', () => {
      const decision = buildDecision({ status: 'APPROVED', decisionTimestamp: decisionTime, instrument: 'X' });
      const noTimestamp = buildExecutionResult({ symbol: 'X', submittedAt: null });
      const result = findExecutionCorrelation(decision, [noTimestamp], 30);
      expect(result.matchType).toBe('not-found');
    });

    it('does not match a submission before the decision timestamp', () => {
      const decision = buildDecision({ status: 'APPROVED', decisionTimestamp: decisionTime, instrument: 'X' });
      const before = buildExecutionResult({ symbol: 'X', submittedAt: new Date('2026-07-25T09:59:00Z') });
      const result = findExecutionCorrelation(decision, [before], 30);
      expect(result.matchType).toBe('not-found');
    });
  });
});
