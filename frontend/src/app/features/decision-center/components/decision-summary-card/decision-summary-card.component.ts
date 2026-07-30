import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { SummaryCardState } from '@features/decision-center/models/decision-summary.model';

export type SummaryCardFormat = 'number' | 'percentage';

/**
 * One summary card: a label + a real, sample-based number, OR — when
 * `state="unavailable"` — a dimmed placeholder with a one-line reason,
 * never a fabricated `0`/`—%`. Always rendered in the grid (never
 * omitted) so the module's layout stays a stable place for future
 * backend work to plug into (see this feature's README).
 */
@Component({
  selector: 'app-decision-summary-card',
  standalone: true,
  imports: [CardComponent, DecimalPipe, PercentageFormatPipe],
  templateUrl: './decision-summary-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionSummaryCardComponent {
  readonly icon = input<string>();
  readonly label = input.required<string>();
  readonly state = input.required<SummaryCardState>();
  readonly value = input<number | null>(null);
  readonly format = input<SummaryCardFormat>('number');
  /** Shown under the value when state === 'real-approx' — e.g. "since last restart, last 100 shown". */
  readonly approxNote = input<string>();
  /** Shown instead of a value when state === 'unavailable' — e.g. "No decision persistence exists yet". */
  readonly unavailableReason = input<string>();
}
