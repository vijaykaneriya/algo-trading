import { TestBed } from '@angular/core/testing';

import { DecisionTableComponent } from '@features/decision-center/components/decision-table/decision-table.component';
import { toDecisionKey } from '@features/decision-center/models/decision.model';
import { buildDecision } from '@features/decision-center/testing/decision.testing';
import type { Decision } from '@features/decision-center/models/decision.model';

const DECISIONS: Decision[] = [
  buildDecision({ instrument: 'A', decisionTimestamp: new Date('2026-07-25T10:00:00Z') }),
  buildDecision({ instrument: 'B', decisionTimestamp: new Date('2026-07-25T10:05:00Z') }),
  buildDecision({ instrument: 'C', decisionTimestamp: new Date('2026-07-25T10:02:00Z') }),
];

function setup(decisions: Decision[] = DECISIONS) {
  TestBed.configureTestingModule({ imports: [DecisionTableComponent] });
  const fixture = TestBed.createComponent(DecisionTableComponent);
  fixture.componentRef.setInput('decisions', decisions);
  fixture.detectChanges();
  return fixture;
}

function instrumentCells(fixture: ReturnType<typeof setup>): string[] {
  return Array.from(fixture.nativeElement.querySelectorAll('tbody tr td:nth-child(2)') as NodeListOf<HTMLElement>).map(
    (td) => td.textContent?.trim(),
  ) as string[];
}

describe('DecisionTableComponent', () => {
  it('sorts by timestamp descending by default (most recent first)', () => {
    const fixture = setup();
    expect(instrumentCells(fixture)).toEqual(['B', 'C', 'A']);
  });

  it('clicking the Timestamp header reverses direction', () => {
    const fixture = setup();
    const timestampHeader: HTMLElement = fixture.nativeElement.querySelectorAll('th')[0];
    timestampHeader.click();
    fixture.detectChanges();
    expect(instrumentCells(fixture)).toEqual(['A', 'C', 'B']);
  });

  it('emits rowSelected with the composite decision key when a row is clicked', () => {
    const fixture = setup();
    let selected: string | undefined;
    fixture.componentInstance.rowSelected.subscribe((key: string) => (selected = key));

    fixture.nativeElement.querySelector('tbody tr').click();
    expect(selected).toBe(toDecisionKey(DECISIONS[1])); // most-recent-first, so row 0 is instrument B
  });

  it('paginates client-side: only pageSize rows render per page', () => {
    const many = Array.from({ length: 25 }, (_, i) =>
      buildDecision({ instrument: `I${i}`, decisionTimestamp: new Date(2026, 6, 25, 10, i) }),
    );
    const fixture = setup(many);
    expect(fixture.nativeElement.querySelectorAll('tbody tr').length).toBe(20);

    const nextButton = Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.getAttribute('aria-label')?.includes('Next'),
    )!;
    nextButton.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('tbody tr').length).toBe(5);
  });

  it('shows a skeleton while loading', () => {
    TestBed.configureTestingModule({ imports: [DecisionTableComponent] });
    const fixture = TestBed.createComponent(DecisionTableComponent);
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('table')).toBeFalsy();
  });

  it('shows an error state with a working retry when failed', () => {
    TestBed.configureTestingModule({ imports: [DecisionTableComponent] });
    const fixture = TestBed.createComponent(DecisionTableComponent);
    fixture.componentRef.setInput('failed', true);
    fixture.detectChanges();

    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    fixture.nativeElement.querySelector('button')?.click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no decisions', () => {
    TestBed.configureTestingModule({ imports: [DecisionTableComponent] });
    const fixture = TestBed.createComponent(DecisionTableComponent);
    fixture.componentRef.setInput('decisions', []);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('only renders visible columns', () => {
    const fixture = setup();
    fixture.componentRef.setInput('visibleColumns', new Set(['decisionTimestamp', 'instrument']));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('thead th').length).toBe(2);
  });
});
