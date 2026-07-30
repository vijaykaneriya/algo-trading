import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import { toCsv } from '@features/risk-center/utils/risk-export.util';

function buildRow() {
  return toRiskEvaluation({
    allowed: false,
    rule: 'max_open_positions',
    reason: 'exceeded',
    timestamp: '2026-07-25T10:00:00Z',
    status: 'REJECTED',
    rule_results: [],
    risk_score: 20,
    remaining_daily_loss: null,
    remaining_daily_trades: null,
    remaining_margin: null,
    portfolio_exposure_percent: null,
  });
}

describe('risk-export.util', () => {
  it('produces a header row plus one row per violation', () => {
    const csv = toCsv([buildRow(), buildRow()]);
    const lines = csv.split('\n');
    expect(lines.length).toBe(3);
    expect(lines[0]).toContain('Rule');
    expect(lines[1]).toContain('max_open_positions');
  });

  it('returns just a header row for an empty list', () => {
    expect(toCsv([]).split('\n').length).toBe(1);
  });
});
