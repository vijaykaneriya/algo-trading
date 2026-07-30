import { TestBed } from '@angular/core/testing';

import { ExecutionTabComponent } from '@features/order-center/tabs/execution-tab/execution-tab.component';
import { buildExecutionDetail } from '@features/order-center/testing/order-center.testing';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

function render(enrichment: OrderEnrichment) {
  TestBed.configureTestingModule({ imports: [ExecutionTabComponent] });
  const fixture = TestBed.createComponent(ExecutionTabComponent);
  fixture.componentRef.setInput('enrichment', enrichment);
  fixture.detectChanges();
  return fixture;
}

describe('ExecutionTabComponent', () => {
  it('shows a not-attempted message before any lookup has run', () => {
    const fixture = render({ matchType: 'not-attempted', detail: null });
    expect(fixture.nativeElement.textContent).toContain("hasn't run yet");
  });

  it('shows a not-found message with a Recheck action', () => {
    const fixture = render({ matchType: 'not-found', detail: null });
    expect(fixture.nativeElement.textContent).toContain('No in-memory execution record found');
    expect(fixture.nativeElement.textContent).toContain('Recheck');
  });

  it('discloses a matched result as best-effort, not authoritative', () => {
    const fixture = render({ matchType: 'exact-broker-order-id', detail: buildExecutionDetail() });
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Best-effort match by exact');
    expect(text).toContain('Not a verified, authoritative link');
  });

  it('emits recheckClicked when the button is pressed', () => {
    const fixture = render({ matchType: 'not-found', detail: null });
    let emitted = false;
    fixture.componentInstance.recheckClicked.subscribe(() => (emitted = true));
    fixture.nativeElement.querySelector('button')?.click();
    expect(emitted).toBe(true);
  });
});
