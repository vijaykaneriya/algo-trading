import { TestBed } from '@angular/core/testing';
import { RecentEventsComponent } from '@features/dashboard/components/recent-events/recent-events.component';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

function setup() {
  TestBed.configureTestingModule({ imports: [RecentEventsComponent] });
  const fixture = TestBed.createComponent(RecentEventsComponent);
  fixture.detectChanges();
  return fixture;
}

const EVENT: AuditLogEntry = {
  id: '1',
  timestamp: new Date().toISOString(),
  action: 'ORDER_PLACED',
  entity_type: 'Order',
  entity_id: 'o-1',
  actor: 'system',
  details: {},
};

describe('RecentEventsComponent', () => {
  it('shows a skeleton while loading', () => {
    const fixture = setup();
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
  });

  it('shows an error state with a retry button when failed', () => {
    const fixture = setup();
    fixture.componentRef.setInput('failed', true);
    fixture.detectChanges();
    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no events', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('renders one app-event-card per event', () => {
    const fixture = setup();
    fixture.componentRef.setInput('events', [EVENT, { ...EVENT, id: '2', action: 'ORDER_REJECTED' }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('app-event-card').length).toBe(2);
  });

  it('gives a REJECTED-flavored action a warning tone and a plain action a neutral tone', () => {
    const fixture = setup();
    expect(fixture.componentInstance['toneFor']('ORDER_REJECTED')).toBe('warning');
    expect(fixture.componentInstance['toneFor']('ORDER_PLACED')).toBe('neutral');
  });
});
