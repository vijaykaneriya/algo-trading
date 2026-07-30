import type { OnDestroy, WritableSignal } from '@angular/core';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { catchError, finalize, forkJoin, of, tap } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { RealtimeService } from '@core/realtime/realtime.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';
import type { TradingSessionInfo } from '@features/dashboard/models/market-status.model';

import type { Instrument } from '@features/market-watch/models/instrument.model';
import { enrichWithCandidate, toInstrument } from '@features/market-watch/models/instrument.model';
import type { RawCandidatesResponse, RawWatchlistResponse } from '@features/market-watch/models/instrument.model';
import { isMarketTickPayload, toMarketTick } from '@features/market-watch/models/market-tick.model';

const DEFAULT_REFRESH_INTERVAL_MS = 15_000;
const MIN_REFRESH_INTERVAL_MS = 5_000;

export type MarketWatchSection = 'instruments' | 'candidates' | 'session';

/**
 * Route-scoped (provided in `MarketWatchComponent`'s own `providers:
 * [...]`, exactly like `DashboardService` — see that service's
 * docstring) so its polling timer starts when the Market Watch route
 * activates and stops via `ngOnDestroy` when the operator navigates
 * away, instead of quietly polling the backend forever in the background.
 *
 * **Data source honesty** (see this feature's README "Known data gaps"):
 * `GET instrument/watchlist` is the primary source (the full instrument
 * universe for the configured underlying); `GET scanner/candidates` only
 * *enriches* already-known instruments with volume/OI/bid/ask where
 * available, since it's a filtered subset, not a second universe.
 * Neither endpoint provides OHLC/previous-close/52-week-high-low — those
 * fields stay `null` on every `Instrument`, never fabricated.
 *
 * **Live updates**: no backend WebSocket bridge exists yet (verified —
 * same finding as Frontend Step 5), so this subscribes to the `'market'`
 * topic via `RealtimeService` (the correct integration seam, and the
 * only thing that will need to change once a real feed exists) *and*
 * polls the REST endpoints above on a timer — the actually-working
 * "live-ish" mechanism today, mirroring `DashboardService`'s own
 * auto-refresh pattern.
 */
@Injectable()
export class MarketWatchService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly realtime = inject(RealtimeService);

  private readonly _instruments = signal<Instrument[]>([]);
  readonly instruments = this._instruments.asReadonly();

  readonly session = signal<TradingSessionInfo | null>(null);

  readonly failedSections = signal<ReadonlySet<MarketWatchSection>>(new Set());
  readonly loading = signal(false);
  readonly lastRefreshedAt = signal<Date | null>(null);

  readonly autoRefreshEnabled = signal(true);
  readonly refreshIntervalMs = signal(DEFAULT_REFRESH_INTERVAL_MS);

  readonly instrumentCount = computed(() => this._instruments().length);

  private timerId: ReturnType<typeof setInterval> | null = null;
  private marketTopicSubscribed = false;

  constructor() {
    effect(() => {
      const enabled = this.autoRefreshEnabled();
      const intervalMs = Math.max(MIN_REFRESH_INTERVAL_MS, this.refreshIntervalMs());
      this.stopTimer();
      if (enabled) {
        this.timerId = setInterval(() => this.refresh(), intervalMs);
      }
    });

    // Any future live tick arrives here — see class docstring on why
    // nothing arrives yet. Merged into the same signal REST populates,
    // so a component never needs to know which source last updated a row.
    this.realtime.on('market').subscribe((envelope) => {
      if (!isMarketTickPayload(envelope.payload)) {
        return;
      }
      const tick = toMarketTick(envelope.payload);
      this._instruments.update((list) =>
        list.map((instrument) =>
          instrument.securityId === tick.securityId
            ? {
                ...instrument,
                lastPrice: tick.lastPrice ?? instrument.lastPrice,
                volume: tick.volume ?? instrument.volume,
                openInterest: tick.openInterest ?? instrument.openInterest,
                bid: tick.bid ?? instrument.bid,
                ask: tick.ask ?? instrument.ask,
              }
            : instrument,
        ),
      );
    });
  }

  ngOnDestroy(): void {
    this.stopTimer();
    if (this.marketTopicSubscribed) {
      this.realtime.unsubscribe('market');
    }
  }

  refresh(): void {
    if (!this.marketTopicSubscribed) {
      this.realtime.subscribe('market');
      this.marketTopicSubscribed = true;
    }

    this.loading.set(true);
    const failed = new Set<MarketWatchSection>();

    forkJoin({
      instruments: this.fetchInstruments(failed),
      candidates: this.fetchCandidates(failed),
      session: this.fetchSection('session', API_PATHS.contextSession, this.session, failed),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe(() => {
        this.failedSections.set(failed);
        this.lastRefreshedAt.set(new Date());
        if (failed.size > 0) {
          this.logger.warn(`MarketWatchService: refresh completed with ${failed.size} section(s) failing`, [...failed]);
        }
      });
  }

  private fetchInstruments(failed: Set<MarketWatchSection>): Observable<RawWatchlistResponse | undefined> {
    return this.api.get<RawWatchlistResponse>(API_PATHS.instrumentWatchlist).pipe(
      tap((response) => this._instruments.set(response.instruments.map(toInstrument))),
      catchError((error: ApiError) => {
        this.logger.warn('MarketWatchService: failed to load instrument watchlist', { status: error.status });
        failed.add('instruments');
        return of(undefined);
      }),
    );
  }

  private fetchCandidates(failed: Set<MarketWatchSection>): Observable<RawCandidatesResponse | undefined> {
    return this.api.get<RawCandidatesResponse>(API_PATHS.scannerCandidates).pipe(
      tap((response) => {
        const bySecurityId = new Map(response.candidates.map((c) => [c.security_id, c]));
        this._instruments.update((list) =>
          list.map((instrument) => {
            const candidate = bySecurityId.get(instrument.securityId);
            return candidate ? enrichWithCandidate(instrument, candidate) : instrument;
          }),
        );
      }),
      catchError((error: ApiError) => {
        // Enrichment only — a failure here must not fail the whole refresh.
        this.logger.warn('MarketWatchService: failed to load scanner candidates (enrichment skipped)', { status: error.status });
        failed.add('candidates');
        return of(undefined);
      }),
    );
  }

  private fetchSection<T>(
    section: MarketWatchSection,
    path: string,
    target: WritableSignal<T>,
    failed: Set<MarketWatchSection>,
  ): Observable<T | undefined> {
    return this.api.get<T>(path).pipe(
      tap((value) => target.set(value)),
      catchError((error: ApiError) => {
        this.logger.warn(`MarketWatchService: failed to load '${section}'`, { status: error.status, path });
        failed.add(section);
        return of(undefined);
      }),
    );
  }

  private stopTimer(): void {
    if (this.timerId !== null) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }
}
