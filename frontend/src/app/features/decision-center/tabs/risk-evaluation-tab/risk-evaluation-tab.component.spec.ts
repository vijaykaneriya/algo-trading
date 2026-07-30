import { TestBed } from '@angular/core/testing';

import { RiskEvaluationTabComponent } from '@features/decision-center/tabs/risk-evaluation-tab/risk-evaluation-tab.component';
import { buildRiskEvaluation } from '@features/decision-center/testing/decision.testing';
import type { DecisionCorrelation } from '@features/decision-center/models/decision-row.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

function render(correlation: DecisionCorrelation<RiskEvaluation>) {
  TestBed.configureTestingModule({ imports: [RiskEvaluationTabComponent] });
  const fixture = TestBed.createComponent(RiskEvaluationTabComponent);
  fixture.componentRef.setInput('correlation', correlation);
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('RiskEvaluationTabComponent', () => {
  it('explains that correlation was not attempted', () => {
    const text = render({ matchType: 'not-attempted', windowSeconds: 10, result: null });
    expect(text).toContain('only attempted for APPROVED decisions');
  });

  it('explains a not-found match with a re-check action', () => {
    const text = render({ matchType: 'not-found', windowSeconds: 10, result: null });
    expect(text).toContain('No risk evaluation found');
    expect(text).toContain('Re-check correlation');
  });

  it('discloses a matched result as best-effort, not authoritative', () => {
    const text = render({ matchType: 'time-only', windowSeconds: 10, result: buildRiskEvaluation({ allowed: true }) });
    expect(text).toContain('Best-effort match by time only');
    expect(text).toContain('not verified to be the risk check');
  });
});
