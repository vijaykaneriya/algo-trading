import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { RiskCardState } from '@features/risk-center/models/risk-summary.model';

export type RiskSummaryCardFormat = 'number' | 'percentage' | 'currency';

/**
 * One summary card, 4 states (see `risk-summary.model.ts` for why this is
 * a distinct, feature-local union from Decision Center's 2-state one):
 * `'real'`/`'real-derived'` render a value normally (derived ones carry a
 * small "derived" tag so an operator never mistakes client math for a
 * backend figure); `'unavailable'` is dimmed with a "Not available"
 * tooltip explaining the backend gap; `'not-applicable'` is plain,
 * undimmed informational text — it will never populate because the
 * concept doesn't apply to this platform, so it must not look "pending"
 * or broken. Always rendered in the grid, never omitted, never fabricated.
 */
@Component({
  selector: 'app-risk-summary-card',
  standalone: true,
  imports: [CardComponent, DecimalPipe, PercentageFormatPipe],
  templateUrl: './risk-summary-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskSummaryCardComponent {
  readonly icon = input<string>();
  readonly label = input.required<string>();
  readonly state = input.required<RiskCardState>();
  readonly value = input<number | null>(null);
  readonly format = input<RiskSummaryCardFormat>('number');
  /** Shown under the value when state is 'real' or 'real-derived'. */
  readonly note = input<string>();
  /** Shown instead of a value when state === 'unavailable'. */
  readonly unavailableReason = input<string>();
  /** Shown instead of a value when state === 'not-applicable'. */
  readonly notApplicableReason = input<string>();
}
