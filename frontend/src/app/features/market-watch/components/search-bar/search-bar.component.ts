import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import type { Instrument, OptionType } from '@features/market-watch/models/instrument.model';

export interface MarketWatchSearchFilters {
  query: string;
  exchange: string | null;
  optionType: OptionType | null;
}

const DEBOUNCE_MS = 250;

/**
 * Symbol/name search + Exchange/Instrument-Type filters + autocomplete +
 * recent searches. The debounced text stream is a genuine use of RxJS
 * for a discrete event stream (matches the Real-Time Foundation's own
 * "signals for state, RxJS for streams" convention) — everything else
 * here is a plain signal. No backend search endpoint exists (see this
 * feature's README), so suggestions/filtering are computed client-side
 * over the `instruments` input the parent already has loaded; swapping
 * in a real backend search later only changes `MarketWatchComponent`'s
 * handler for `filtersChanged`, not this component.
 */
@Component({
  selector: 'app-search-bar',
  standalone: true,
  templateUrl: './search-bar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SearchBarComponent {
  readonly instruments = input<Instrument[]>([]);
  readonly recentSearches = input<string[]>([]);

  readonly filtersChanged = output<MarketWatchSearchFilters>();
  readonly searchRecorded = output<string>();

  protected readonly queryText = signal('');
  protected readonly exchange = signal<string | null>(null);
  protected readonly optionType = signal<OptionType | null>(null);
  protected readonly suggestionsOpen = signal(false);

  private readonly queryInput$ = new Subject<string>();

  protected readonly exchangeOptions = computed(() => [...new Set(this.instruments().map((i) => i.exchange))].sort());

  protected readonly suggestions = computed(() => {
    const query = this.queryText().trim().toLowerCase();
    if (query.length === 0) return [];
    const symbols = [...new Set(this.instruments().map((i) => i.tradingSymbol))];
    return symbols.filter((symbol) => symbol.toLowerCase().includes(query)).slice(0, 8);
  });

  constructor() {
    this.queryInput$.pipe(debounceTime(DEBOUNCE_MS), distinctUntilChanged(), takeUntilDestroyed()).subscribe((query) => {
      this.queryText.set(query);
      this.emitFilters();
    });
  }

  protected onInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.suggestionsOpen.set(value.trim().length > 0);
    this.queryInput$.next(value);
  }

  protected onExchangeChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.exchange.set(value === '' ? null : value);
    this.emitFilters();
  }

  protected onOptionTypeChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.optionType.set(value === '' ? null : (value as OptionType));
    this.emitFilters();
  }

  protected selectSuggestion(symbol: string): void {
    this.queryText.set(symbol);
    this.suggestionsOpen.set(false);
    this.searchRecorded.emit(symbol);
    this.emitFilters();
  }

  protected selectRecentSearch(query: string): void {
    this.queryText.set(query);
    this.emitFilters();
  }

  protected onBlur(): void {
    // Deferred so a suggestion click's own event still fires first.
    setTimeout(() => this.suggestionsOpen.set(false), 150);
    const query = this.queryText().trim();
    if (query.length > 0) {
      this.searchRecorded.emit(query);
    }
  }

  protected clear(): void {
    this.queryText.set('');
    this.exchange.set(null);
    this.optionType.set(null);
    this.suggestionsOpen.set(false);
    this.emitFilters();
  }

  private emitFilters(): void {
    this.filtersChanged.emit({ query: this.queryText().trim(), exchange: this.exchange(), optionType: this.optionType() });
  }
}
