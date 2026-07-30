import { TestBed } from '@angular/core/testing';

import { LifecycleTabComponent } from '@features/order-center/tabs/lifecycle-tab/lifecycle-tab.component';
import { buildExecutionDetail, buildOrder } from '@features/order-center/testing/order-center.testing';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

function setup(enrichment: OrderEnrichment) {
  TestBed.configureTestingModule({ imports: [LifecycleTabComponent] });
  const fixture = TestBed.createComponent(LifecycleTabComponent);
  fixture.componentRef.setInput('order', buildOrder());
  fixture.componentRef.setInput('enrichment', enrichment);
  fixture.detectChanges();
  return fixture;
}

describe('LifecycleTabComponent', () => {
  it('always shows the disclosure banner explaining no discrete lifecycle events exist', () => {
    const fixture = setup({ matchType: 'not-attempted', detail: null });
    expect(fixture.nativeElement.textContent).toContain('never individually timestamped or persisted');
  });

  it('shows only the Placed event when no enrichment match exists', () => {
    const fixture = setup({ matchType: 'not-found', detail: null });
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Placed');
    expect(text).toContain('No in-memory execution record matched');
  });

  it('shows the real submitted/accepted/completed milestones and current phase when matched', () => {
    const fixture = setup({ matchType: 'exact-broker-order-id', detail: buildExecutionDetail() });
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Submitted');
    expect(text).toContain('Broker Acknowledged');
    expect(text).toContain('Completed');
    expect(text).toContain('Current Phase');
  });
});
