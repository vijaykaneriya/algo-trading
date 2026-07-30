import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import type { OrderCardState } from '@features/order-center/models/order-summary.model';

export type OrderSummaryCardFormat = 'number' | 'duration';

/**
 * One summary card, 3-state (see `order-summary.model.ts`). `'real'`/
 * `'real-derived'` render a value normally (derived ones carry a small
 * "derived" tag so an operator never mistakes a sample-based average for
 * a lifetime backend figure); `'unavailable'` is dimmed with a tooltip
 * explaining the backend gap. Always rendered in the grid, never
 * omitted, never fabricated.
 */
@Component({
  selector: 'app-order-summary-card',
  standalone: true,
  imports: [CardComponent, DecimalPipe],
  templateUrl: './order-summary-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderSummaryCardComponent {
  readonly icon = input<string>();
  readonly label = input.required<string>();
  readonly state = input.required<OrderCardState>();
  readonly value = input<number | null>(null);
  readonly format = input<OrderSummaryCardFormat>('number');
  /** Shown under the value when state is 'real' or 'real-derived'. */
  readonly note = input<string>();
  /** Shown instead of a value when state === 'unavailable'. */
  readonly unavailableReason = input<string>();

  protected readonly formattedDuration = computed(() => {
    const seconds = this.value();
    if (seconds === null) return '—';
    if (seconds < 60) return `${seconds.toFixed(1)}s`;
    const minutes = Math.floor(seconds / 60);
    const remainder = Math.round(seconds % 60);
    return `${minutes}m ${remainder}s`;
  });
}
