import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';

export type MetricFormat = 'currency' | 'number' | 'percentage';
export type MetricTone = 'success' | 'danger' | 'neutral';

/**
 * A label + one big formatted number, optionally colored by tone —
 * covers every numeric tile in the spec (Today's P&L, Available/Used
 * Margin, Realised/Unrealised P&L, Today's Orders, Open Positions,
 * Active Trades, Pending/Rejected/Completed Orders) rather than
 * building separate MetricCard/StatisticCard/TradeSummaryCard/
 * PositionSummaryCard components for what is structurally the same
 * "label + number" shape every time — see the dashboard README's
 * Component Responsibilities section for why.
 *
 * Deliberately does NOT compute tone from the value's sign itself
 * (e.g. negative P&L → red) — the caller passes `tone` explicitly, so
 * this component has no opinion on what "good" or "bad" means for any
 * given metric (a "Rejected Orders" count of 5 isn't "good" the way a
 * positive P&L is, even though both are positive numbers).
 */
@Component({
  selector: 'app-metric-card',
  standalone: true,
  imports: [CardComponent, CurrencyCompactPipe, PercentageFormatPipe, DecimalPipe],
  templateUrl: './metric-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MetricCardComponent {
  readonly icon = input<string>();
  readonly label = input.required<string>();
  readonly value = input.required<number>();
  readonly format = input<MetricFormat>('number');
  readonly tone = input<MetricTone>('neutral');
  readonly subtext = input<string>();
}
