import { TestBed } from '@angular/core/testing';

import { RiskViolationsTableComponent } from '@features/risk-center/components/risk-violations-table/risk-violations-table.component';
import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import { VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD } from '@features/risk-center/risk-center.constants';

function buildViolation(overrides: Partial<{ rule: string; timestamp: string; riskScore: number }> = {}): RiskEvaluation {
  return toRiskEvaluation({
    allowed: false,
    rule: overrides.rule ?? 'max_open_positions',
    reason: 'exceeded',
    timestamp: overrides.timestamp ?? '2026-07-25T10:00:00Z',
    status: 'REJECTED',
    rule_results: [],
    risk_score: overrides.riskScore ?? 20,
    remaining_daily_loss: null,
    remaining_daily_trades: null,
    remaining_margin: null,
    portfolio_exposure_percent: null,
  });
}

function setup(violations: RiskEvaluation[]) {
  TestBed.configureTestingModule({ imports: [RiskViolationsTableComponent] });
  const fixture = TestBed.createComponent(RiskViolationsTableComponent);
  fixture.componentRef.setInput('violations', violations);
  fixture.detectChanges();
  return fixture;
}

describe('RiskViolationsTableComponent', () => {
  it('sorts by timestamp descending by default', () => {
    const fixture = setup([
      buildViolation({ rule: 'A', timestamp: '2026-07-25T10:00:00Z' }),
      buildViolation({ rule: 'B', timestamp: '2026-07-25T10:05:00Z' }),
    ]);
    const ruleCells = Array.from(fixture.nativeElement.querySelectorAll('tbody tr td:nth-child(2)') as NodeListOf<HTMLElement>).map((td) =>
      td.textContent?.trim(),
    );
    expect(ruleCells).toEqual(['B', 'A']);
  });

  it('emits rowSelected with the clicked violation', () => {
    const violation = buildViolation();
    const fixture = setup([violation]);
    let selected: RiskEvaluation | undefined;
    fixture.componentInstance.rowSelected.subscribe((v: RiskEvaluation) => (selected = v));

    fixture.nativeElement.querySelector('tbody tr').click();
    expect(selected?.rule).toBe(violation.rule);
  });

  it('shows the size-disclosure banner once the loaded set exceeds the threshold', () => {
    const many = Array.from({ length: VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD + 1 }, (_, i) => buildViolation({ rule: `R${i}` }));
    const fixture = setup(many);
    expect(fixture.nativeElement.textContent).toContain('exceeds');
  });

  it('does not show the size-disclosure banner under the threshold', () => {
    const fixture = setup([buildViolation()]);
    expect(fixture.nativeElement.textContent).not.toContain('exceeds');
  });

  it('shows an empty state when there are no violations', () => {
    const fixture = setup([]);
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('shows a skeleton while loading', () => {
    TestBed.configureTestingModule({ imports: [RiskViolationsTableComponent] });
    const fixture = TestBed.createComponent(RiskViolationsTableComponent);
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
  });
});
