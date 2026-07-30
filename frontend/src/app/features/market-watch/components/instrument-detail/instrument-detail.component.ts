import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output } from '@angular/core';
import { DatePipe } from '@angular/common';

import { CardComponent } from '@shared/components/card/card.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { HumanizeEnumPipe } from '@shared/pipes/humanize-enum.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { QuoteCardComponent } from '@features/market-watch/components/quote-card/quote-card.component';
import { FavoriteButtonComponent } from '@features/market-watch/components/favorite-button/favorite-button.component';
import { toneForInstrumentStatus, toneToBadgeVariant } from '@features/market-watch/utils/market-watch-tone.util';
import type { Instrument } from '@features/market-watch/models/instrument.model';

/**
 * The spec's right-panel "Instrument Detail Card" — quote summary, OHLC,
 * volume (via `QuoteCardComponent`), market depth and mini-chart
 * placeholders (spec: "Market Depth (foundation)", "Do NOT build
 * advanced charts" — `EmptyStateComponent` reused rather than two new
 * bespoke placeholder components), and instrument metadata. Pure
 * presentation — reads only what's passed in, no fetching of its own.
 */
@Component({
  selector: 'app-instrument-detail',
  standalone: true,
  imports: [CardComponent, BadgeComponent, ButtonComponent, EmptyStateComponent, QuoteCardComponent, FavoriteButtonComponent, HumanizeEnumPipe, RelativeTimePipe, DatePipe],
  templateUrl: './instrument-detail.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InstrumentDetailComponent {
  readonly instrument = input<Instrument | null>(null);
  readonly isFavorite = input(false, { transform: booleanAttribute });
  readonly inActiveWatchlist = input(false, { transform: booleanAttribute });
  readonly activeWatchlistName = input<string>('watchlist');

  readonly favoriteToggled = output<void>();
  readonly addToWatchlist = output<void>();
  readonly removeFromWatchlist = output<void>();

  protected readonly statusVariant = computed(() => {
    const instrument = this.instrument();
    return instrument ? toneToBadgeVariant(toneForInstrumentStatus(instrument.status)) : 'secondary';
  });
}
