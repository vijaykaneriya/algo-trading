import { buildRawRiskDecision } from '@features/decision-center/testing/decision.testing';
import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

describe('risk-evaluation.model', () => {
  it('maps a RawRiskDecision to its camelCase domain equivalent, including rule_results', () => {
    const raw = buildRawRiskDecision({
      rule_results: [{ rule: 'max_daily_loss', allowed: false, reason: 'exceeded' }],
      portfolio_exposure_percent: 42.5,
    });
    const evaluation = toRiskEvaluation(raw);
    expect(evaluation.timestamp).toBeInstanceOf(Date);
    expect(evaluation.ruleResults).toEqual([{ rule: 'max_daily_loss', allowed: false, reason: 'exceeded' }]);
    expect(evaluation.portfolioExposurePercent).toBe(42.5);
  });
});
