import { TestBed } from '@angular/core/testing';

import { ExecutionReadinessTabComponent } from '@features/decision-center/tabs/execution-readiness-tab/execution-readiness-tab.component';
import { buildExecutionResult } from '@features/decision-center/testing/decision.testing';
import type { DecisionCorrelation } from '@features/decision-center/models/decision-row.model';
import type { ExecutionResult } from '@features/decision-center/models/execution-readiness.model';

function render(correlation: DecisionCorrelation<ExecutionResult>) {
  TestBed.configureTestingModule({ imports: [ExecutionReadinessTabComponent] });
  const fixture = TestBed.createComponent(ExecutionReadinessTabComponent);
  fixture.componentRef.setInput('correlation', correlation);
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('ExecutionReadinessTabComponent', () => {
  it('discloses a matched result as best-effort and shows honest-empty queue/broker fields', () => {
    const text = render({ matchType: 'symbol-and-window', windowSeconds: 30, result: buildExecutionResult() });
    expect(text).toContain('Best-effort match by symbol + time');
    expect(text).toContain('Execution Queue Position');
    expect(text).toContain('Not available');
    expect(text).toContain('Broker Availability');
  });

  it('explains a not-found match with a re-check action', () => {
    const text = render({ matchType: 'not-found', windowSeconds: 30, result: null });
    expect(text).toContain('No execution found');
    expect(text).toContain('Re-check correlation');
  });
});
