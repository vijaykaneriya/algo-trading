import { toneForConfidenceScore, toneForDecisionStatus } from '@features/decision-center/utils/decision-status.util';
import type { DecisionStatus } from '@features/decision-center/models/decision.model';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

describe('decision-status.util', () => {
  const statusCases: [DecisionStatus, StatusTone][] = [
    ['APPROVED', 'success'],
    ['REJECTED', 'danger'],
    ['WAIT', 'info'],
    ['HOLD', 'neutral'],
  ];
  for (const [status, tone] of statusCases) {
    it(`maps status ${status} to tone ${tone}`, () => {
      expect(toneForDecisionStatus(status)).toBe(tone);
    });
  }

  const confidenceCases: [number, StatusTone][] = [
    [90, 'success'],
    [75, 'success'],
    [60, 'warning'],
    [50, 'warning'],
    [30, 'danger'],
  ];
  for (const [score, tone] of confidenceCases) {
    it(`maps confidence ${score} to tone ${tone}`, () => {
      expect(toneForConfidenceScore(score)).toBe(tone);
    });
  }
});
