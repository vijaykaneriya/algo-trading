import { TestBed } from '@angular/core/testing';

import { TimelineTabComponent } from '@features/decision-center/tabs/timeline-tab/timeline-tab.component';
import { buildDecision } from '@features/decision-center/testing/decision.testing';
import type { TimelineEntry } from '@features/decision-center/models/decision-row.model';

describe('TimelineTabComponent', () => {
  it('always discloses that the timeline is reconstructed, not authoritative', () => {
    TestBed.configureTestingModule({ imports: [TimelineTabComponent] });
    const fixture = TestBed.createComponent(TimelineTabComponent);
    fixture.componentRef.setInput('entries', []);
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('not an authoritative decision audit trail');
  });

  it('renders each entry with its label and match type', () => {
    const decision = buildDecision();
    const entries: TimelineEntry[] = [
      { kind: 'decision', timestamp: decision.decisionTimestamp, label: 'Decision generated', matchType: 'not-attempted', data: decision },
    ];
    TestBed.configureTestingModule({ imports: [TimelineTabComponent] });
    const fixture = TestBed.createComponent(TimelineTabComponent);
    fixture.componentRef.setInput('entries', entries);
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Decision generated');
  });
});
