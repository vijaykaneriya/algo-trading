import { TestBed } from '@angular/core/testing';

import { TimelineTabComponent } from '@features/order-center/tabs/timeline-tab/timeline-tab.component';
import { buildExecutionDetail, buildOrder } from '@features/order-center/testing/order-center.testing';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

function setup(enrichment: OrderEnrichment) {
  TestBed.configureTestingModule({ imports: [TimelineTabComponent] });
  const fixture = TestBed.createComponent(TimelineTabComponent);
  fixture.componentRef.setInput('order', buildOrder());
  fixture.componentRef.setInput('enrichment', enrichment);
  fixture.detectChanges();
  return fixture;
}

describe('TimelineTabComponent', () => {
  it('always discloses that the timeline is reconstructed, not authoritative', () => {
    const fixture = setup({ matchType: 'not-attempted', detail: null });
    expect(fixture.nativeElement.textContent).toContain('not an authoritative decision/order audit trail');
  });

  it('shows only the Placed point when no enrichment match exists', () => {
    const fixture = setup({ matchType: 'not-found', detail: null });
    const points = fixture.nativeElement.querySelectorAll('li');
    expect(points.length).toBe(1);
    expect(points[0].textContent).toContain('Placed');
  });

  it('composes all real points in chronological order when matched, marking non-Placed ones best-effort', () => {
    const fixture = setup({ matchType: 'exact-broker-order-id', detail: buildExecutionDetail() });
    const points = Array.from(fixture.nativeElement.querySelectorAll('li') as NodeListOf<HTMLElement>);
    expect(points.length).toBe(4); // Placed + Submitted + Broker Acknowledged + Completed
    expect(points[0].textContent).toContain('Placed');
    expect(points[0].textContent).not.toContain('best-effort');
    expect(points[1].textContent).toContain('best-effort');
  });
});
