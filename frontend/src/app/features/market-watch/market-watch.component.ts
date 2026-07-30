import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { ConnectionStatusIndicatorComponent } from '@shared/components/connection-status-indicator/connection-status-indicator.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

import { MarketWatchService } from '@features/market-watch/services/market-watch.service';
import { WatchlistService } from '@features/market-watch/services/watchlist.service';
import { WatchlistPanelComponent } from '@features/market-watch/components/watchlist-panel/watchlist-panel.component';
import { SearchBarComponent } from '@features/market-watch/components/search-bar/search-bar.component';
import type { MarketWatchSearchFilters } from '@features/market-watch/components/search-bar/search-bar.component';
import { InstrumentTableComponent } from '@features/market-watch/components/instrument-table/instrument-table.component';
import { InstrumentDetailComponent } from '@features/market-watch/components/instrument-detail/instrument-detail.component';
import { MarketStatusBadgeComponent } from '@features/market-watch/components/market-status-badge/market-status-badge.component';
import { DEFAULT_WATCHLIST_ID } from '@features/market-watch/models/watchlist.model';

/**
 * The Market Watch page — see `README.md` for full architecture. This
 * component does no fetching itself: `MarketWatchService` (provided
 * below, route-scoped like `DashboardService`) owns raw data,
 * `WatchlistService` (root-provided) owns user preferences, and this
 * component only derives presentation state (the filtered/sorted
 * instrument list, which instrument is selected) as computed signals
 * and forwards every user action to the right service.
 *
 * **Default view is "All Instruments"**, not the (initially empty)
 * default watchlist — `activeWatchlistId() === null` means "show
 * everything MarketWatchService has fetched"; picking a specific
 * watchlist in the left panel narrows the center table to just that
 * watchlist's instruments.
 */
@Component({
  selector: 'app-market-watch',
  standalone: true,
  imports: [
    PageContainerComponent,
    ButtonComponent,
    ConnectionStatusIndicatorComponent,
    RelativeTimePipe,
    WatchlistPanelComponent,
    SearchBarComponent,
    InstrumentTableComponent,
    InstrumentDetailComponent,
    MarketStatusBadgeComponent,
  ],
  providers: [MarketWatchService],
  templateUrl: './market-watch.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarketWatchComponent implements OnInit {
  protected readonly marketWatch = inject(MarketWatchService);
  protected readonly watchlist = inject(WatchlistService);

  protected readonly activeWatchlistId = signal<string | null>(null);
  private readonly filters = signal<MarketWatchSearchFilters>({ query: '', exchange: null, optionType: null });

  protected readonly activeWatchlist = computed(() => {
    const id = this.activeWatchlistId();
    return id ? this.watchlist.watchlists().find((w) => w.id === id) ?? null : null;
  });

  protected readonly filteredInstruments = computed(() => {
    const activeWatchlist = this.activeWatchlist();
    const { query, exchange, optionType } = this.filters();
    const lowerQuery = query.toLowerCase();

    return this.marketWatch.instruments().filter((instrument) => {
      if (activeWatchlist && !activeWatchlist.instrumentKeys.includes(instrument.key)) return false;
      if (lowerQuery && !instrument.tradingSymbol.toLowerCase().includes(lowerQuery)) return false;
      if (exchange && instrument.exchange !== exchange) return false;
      if (optionType && instrument.optionType !== optionType) return false;
      return true;
    });
  });

  protected readonly selectedInstrument = computed(() => {
    const key = this.watchlist.selectedKey();
    return key ? this.marketWatch.instruments().find((i) => i.key === key) ?? null : null;
  });

  protected readonly selectedIsFavorite = computed(() => {
    const instrument = this.selectedInstrument();
    return !!instrument && this.watchlist.isFavorite(instrument.key);
  });

  protected readonly selectedInWatchlist = computed(() => {
    const instrument = this.selectedInstrument();
    const watchlistId = this.activeWatchlistId() ?? DEFAULT_WATCHLIST_ID;
    const watchlist = this.watchlist.watchlists().find((w) => w.id === watchlistId);
    return !!instrument && !!watchlist && watchlist.instrumentKeys.includes(instrument.key);
  });

  protected readonly targetWatchlistName = computed(() => {
    const id = this.activeWatchlistId() ?? DEFAULT_WATCHLIST_ID;
    return this.watchlist.watchlists().find((w) => w.id === id)?.name ?? 'watchlist';
  });

  ngOnInit(): void {
    this.marketWatch.refresh();
  }

  protected onRefresh(): void {
    this.marketWatch.refresh();
  }

  protected onFiltersChanged(filters: MarketWatchSearchFilters): void {
    this.filters.set(filters);
  }

  protected onSearchRecorded(query: string): void {
    this.watchlist.recordSearch(query);
  }

  protected onRowSelected(key: string): void {
    this.watchlist.selectInstrument(key);
  }

  protected onFavoriteToggled(key: string): void {
    this.watchlist.toggleFavorite(key);
  }

  protected onSelectedFavoriteToggled(): void {
    const instrument = this.selectedInstrument();
    if (instrument) {
      this.watchlist.toggleFavorite(instrument.key);
    }
  }

  protected onAllInstrumentsSelected(): void {
    this.activeWatchlistId.set(null);
  }

  protected onWatchlistSelected(id: string): void {
    this.activeWatchlistId.set(id);
  }

  protected onWatchlistCreated(name: string): void {
    this.watchlist.createWatchlist(name);
  }

  protected onWatchlistDeleted(id: string): void {
    this.watchlist.deleteWatchlist(id);
    if (this.activeWatchlistId() === id) {
      this.activeWatchlistId.set(null);
    }
  }

  protected onWatchlistPinToggled(id: string): void {
    this.watchlist.togglePinned(id);
  }

  protected onAddToWatchlist(): void {
    const instrument = this.selectedInstrument();
    if (!instrument) return;
    this.watchlist.addInstrument(this.activeWatchlistId() ?? DEFAULT_WATCHLIST_ID, instrument.key);
  }

  protected onRemoveFromWatchlist(): void {
    const instrument = this.selectedInstrument();
    if (!instrument) return;
    this.watchlist.removeInstrument(this.activeWatchlistId() ?? DEFAULT_WATCHLIST_ID, instrument.key);
  }
}
