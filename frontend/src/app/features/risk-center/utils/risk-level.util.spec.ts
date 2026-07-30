import { riskLevelFromScore, toneForRiskLevel } from '@features/risk-center/utils/risk-level.util';
import type { RiskLevel } from '@features/risk-center/utils/risk-level.util';

describe('risk-level.util', () => {
  const cases: [number, RiskLevel][] = [
    [100, 'LOW'],
    [75, 'LOW'],
    [74, 'MODERATE'], // regression guard for the boundary just below the LOW cutoff
    [60, 'MODERATE'],
    [50, 'MODERATE'],
    [49, 'ELEVATED'],
    [25, 'ELEVATED'],
    [10, 'CRITICAL'],
    [0, 'CRITICAL'],
  ];

  for (const [score, level] of cases) {
    it(`bands a risk_score of ${score} as ${level} — HIGH score means SAFE, per RiskScorer's own docstring`, () => {
      expect(riskLevelFromScore(score)).toBe(level);
    });
  }

  it('maps each level to a tone', () => {
    expect(toneForRiskLevel('LOW')).toBe('success');
    expect(toneForRiskLevel('CRITICAL')).toBe('danger');
  });
});
