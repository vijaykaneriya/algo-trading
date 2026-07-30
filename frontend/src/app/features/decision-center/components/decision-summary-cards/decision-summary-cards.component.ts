import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { DecisionSummaryCardComponent } from '@features/decision-center/components/decision-summary-card/decision-summary-card.component';
import type { DecisionSummaryMetrics } from '@features/decision-center/models/decision-summary.model';

/**
 * All 10 cards the spec asks for, every one visible in the same grid —
 * 6 are real numbers computed from the bounded, volatile in-memory
 * `/decision/history` sample; 4 have no backend data source at all and
 * render as honest, dimmed "Not available" placeholders rather than
 * being silently dropped from the layout or showing a fabricated 0.
 * See this feature's README "Known data gaps" for the full reasoning.
 */
@Component({
  selector: 'app-decision-summary-cards',
  standalone: true,
  imports: [DecisionSummaryCardComponent],
  templateUrl: './decision-summary-cards.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionSummaryCardsComponent {
  readonly summary = input.required<DecisionSummaryMetrics>();
}
