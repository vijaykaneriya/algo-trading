import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import type { Instrument } from '@features/market-watch/models/instrument.model';
import type { Watchlist } from '@features/market-watch/models/watchlist.model';
import { DEFAULT_WATCHLIST_ID } from '@features/market-watch/models/watchlist.model';

/**
 * Left panel: Watchlists (default + custom, pinnable), Favorites, and
 * Recently Viewed — the spec's "Groups" is treated as a synonym for
 * "Watchlists" rather than a fourth, separate concept (no backend
 * grouping concept exists to distinguish them — see README). Pure
 * presentation: every mutation is an output `MarketWatchComponent`
 * forwards to `WatchlistService`; this component holds no watchlist
 * state of its own beyond the transient "new watchlist name" text field.
 */
@Component({
  selector: 'app-watchlist-panel',
  standalone: true,
  imports: [EmptyStateComponent],
  templateUrl: './watchlist-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WatchlistPanelComponent {
  readonly watchlists = input<Watchlist[]>([]);
  readonly favoriteKeys = input<ReadonlySet<string>>(new Set());
  readonly recentlyViewed = input<string[]>([]);
  readonly instruments = input<Instrument[]>([]);
  readonly activeWatchlistId = input<string | null>(null);

  readonly allInstrumentsSelected = output<void>();
  readonly watchlistSelected = output<string>();
  readonly watchlistCreated = output<string>();
  readonly watchlistDeleted = output<string>();
  readonly watchlistPinToggled = output<string>();
  readonly instrumentSelected = output<string>();

  protected readonly newWatchlistName = signal('');
  protected readonly defaultWatchlistId = DEFAULT_WATCHLIST_ID;

  private readonly instrumentByKey = computed(() => new Map(this.instruments().map((i) => [i.key, i])));

  protected readonly favoriteInstruments = computed(() =>
    [...this.favoriteKeys()].map((key) => this.instrumentByKey().get(key)).filter((i): i is Instrument => !!i),
  );

  protected readonly recentlyViewedInstruments = computed(() =>
    this.recentlyViewed()
      .map((key) => this.instrumentByKey().get(key))
      .filter((i): i is Instrument => !!i),
  );

  protected symbolFor(key: string): string {
    return this.instrumentByKey().get(key)?.tradingSymbol ?? key;
  }

  protected onCreateWatchlist(): void {
    const name = this.newWatchlistName().trim();
    if (name.length === 0) {
      return;
    }
    this.watchlistCreated.emit(name);
    this.newWatchlistName.set('');
  }

  protected onNameInput(event: Event): void {
    this.newWatchlistName.set((event.target as HTMLInputElement).value);
  }
}
