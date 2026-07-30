import { TestBed } from '@angular/core/testing';

import { AuditTrailTabComponent } from '@features/decision-center/tabs/audit-trail-tab/audit-trail-tab.component';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

describe('AuditTrailTabComponent', () => {
  it('explains why an empty result is expected, rather than a generic empty state', () => {
    TestBed.configureTestingModule({ imports: [AuditTrailTabComponent] });
    const fixture = TestBed.createComponent(AuditTrailTabComponent);
    fixture.componentRef.setInput('entries', []);
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain("doesn't write to it yet");
  });

  it('renders real entries in a table when present', () => {
    const entry: AuditLogEntry = {
      id: '1',
      timestamp: '2026-07-25T10:00:00Z',
      action: 'decision_created',
      entity_type: 'Decision',
      entity_id: 'abc',
      actor: 'system',
      details: {},
    };
    TestBed.configureTestingModule({ imports: [AuditTrailTabComponent] });
    const fixture = TestBed.createComponent(AuditTrailTabComponent);
    fixture.componentRef.setInput('entries', [entry]);
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('decision_created');
  });
});
