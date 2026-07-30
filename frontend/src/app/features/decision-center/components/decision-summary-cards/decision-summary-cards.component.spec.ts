import type { ComponentFixture } from '@angular/core/testing';
import { TestBed } from '@angular/core/testing';

import { DecisionSummaryCardsComponent } from '@features/decision-center/components/decision-summary-cards/decision-summary-cards.component';
import type { DecisionSummaryMetrics } from '@features/decision-center/models/decision-summary.model';

const METRICS: DecisionSummaryMetrics = {
  sampleSize: 5,
  todaysDecisions: 3,
  approvedCount: 2,
  rejectedCount: 1,
  waitHoldCount: 2,
  approvalRatePercent: 66.7,
  avgConfidenceScore: 60,
};

describe('DecisionSummaryCardsComponent', () => {
  let fixture: ComponentFixture<DecisionSummaryCardsComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({ imports: [DecisionSummaryCardsComponent] });
    fixture = TestBed.createComponent(DecisionSummaryCardsComponent);
    fixture.componentRef.setInput('summary', METRICS);
    fixture.detectChanges();
  });

  it('renders all 10 cards', () => {
    const cards = fixture.nativeElement.querySelectorAll('app-decision-summary-card');
    expect(cards.length).toBe(10);
  });

  it('renders the 6 real-approx cards with a numeric value, and the 4 unavailable cards with "Not available"', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain("Today's Decisions");
    expect(text).toContain('3'); // todaysDecisions
    expect(text).toContain('Not available');
    // Exactly 4 unavailable cards.
    const occurrences = text.split('Not available').length - 1;
    expect(occurrences).toBe(4);
  });
});
