import { toneForRiskStatus } from '@features/risk-center/utils/risk-status.util';
import type { RiskStatus } from '@features/decision-center/models/risk-evaluation.model';

describe('risk-status.util', () => {
  const cases: [RiskStatus, string][] = [
    ['APPROVED', 'success'],
    ['REJECTED', 'danger'],
    ['WAIT', 'info'],
  ];
  for (const [status, tone] of cases) {
    it(`maps status ${status} to tone ${tone}`, () => {
      expect(toneForRiskStatus(status)).toBe(tone);
    });
  }
});
