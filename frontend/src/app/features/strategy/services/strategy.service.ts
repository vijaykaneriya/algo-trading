import type { OnDestroy } from '@angular/core';
import { Injectable, computed, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { catchError, finalize, map, of, tap } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { NotificationService } from '@core/services/notification.service';
import { RealtimeService } from '@core/realtime/realtime.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';

import type {
  RawStrategy,
  RawStrategyListResponse,
  RawStrategySignal,
  RawStrategyStatistics,
  Strategy,
  StrategyConfigPatch,
  StrategySignal,
  StrategyStatistics,
} from '@features/strategy/models/strategy.model';
import {
  isConfigUpdatedPayload,
  isRawStrategyPayload,
  toRawConfigPatch,
  toStrategy,
  toStrategyConfig,
  toStrategySignal,
  toStrategyStatistics,
} from '@features/strategy/models/strategy.model';

export type StrategyAction = 'enable' | 'disable' | 'pause' | 'resume';

/**
 * Route-scoped (provided in `StrategyComponent`'s own `providers: [...]`,
 * same reasoning as `MarketWatchService`/`DashboardService`) — owns the
 * strategy list, the currently-selected strategy's statistics/recent
 * signals, and every mutating action (enable/disable/pause/resume/config
 * update). Every mutation calls the real backend
 * (`api/v1/routes/strategy.py`) and applies the response it gets back;
 * nothing here computes a status/health/statistic itself — see this
 * feature's models file for why `approved`/`rejected`/`confidence`/
 * `decisionStatus`/`executionStatus` are allowed to be `null` (the
 * Decision Engine doesn't persist those outcomes yet).
 *
 * Subscribes to the `'strategy'` RealtimeService topic once activated —
 * `status_changed`/`config_updated` events patch the in-memory list in
 * place, so another tab/session enabling or reconfiguring a strategy is
 * reflected here without a manual refresh.
 */
@Injectable()
export class StrategyService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);
  private readonly realtime = inject(RealtimeService);

  private readonly _strategies = signal<Strategy[]>([]);
  readonly strategies = this._strategies.asReadonly();

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly lastRefreshedAt = signal<Date | null>(null);

  private readonly _selectedName = signal<string | null>(null);
  readonly selectedName = this._selectedName.asReadonly();
  readonly selectedStrategy = computed(() => {
    const name = this._selectedName();
    return name ? (this._strategies().find((s) => s.name === name) ?? null) : null;
  });

  private readonly _statistics = signal<StrategyStatistics | null>(null);
  readonly statistics = this._statistics.asReadonly();
  readonly statisticsLoading = signal(false);

  private readonly _recentSignals = signal<StrategySignal[]>([]);
  readonly recentSignals = this._recentSignals.asReadonly();
  readonly signalsLoading = signal(false);

  private readonly _globalRecentSignals = signal<StrategySignal[]>([]);
  readonly globalRecentSignals = this._globalRecentSignals.asReadonly();

  /** `"<name>:<action>"` keys currently in flight — lets a table row show a per-button loading state without a global spinner. */
  private readonly _pendingActions = signal<ReadonlySet<string>>(new Set());
  readonly pendingActions = this._pendingActions.asReadonly();

  private strategyTopicSubscribed = false;

  constructor() {
    this.realtime.on('strategy').subscribe((envelope) => {
      if (envelope.type === 'status_changed' && isRawStrategyPayload(envelope.payload)) {
        this.applyStrategy(toStrategy(envelope.payload));
      } else if (envelope.type === 'config_updated' && isConfigUpdatedPayload(envelope.payload)) {
        const { name, config } = envelope.payload;
        this._strategies.update((list) => list.map((s) => (s.name === name ? { ...s, config: toStrategyConfig(config) } : s)));
      }
    });
  }

  ngOnDestroy(): void {
    if (this.strategyTopicSubscribed) {
      this.realtime.unsubscribe('strategy');
    }
  }

  refresh(): void {
    if (!this.strategyTopicSubscribed) {
      this.realtime.subscribe('strategy');
      this.strategyTopicSubscribed = true;
    }

    this.loading.set(true);
    this.error.set(null);
    this.api
      .get<RawStrategyListResponse>(API_PATHS.strategies)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (response) => {
          this._strategies.set(response.strategies.map(toStrategy));
          this.lastRefreshedAt.set(new Date());
        },
        error: (err: ApiError) => {
          this.logger.warn('StrategyService: failed to load strategies', { status: err.status });
          this.error.set('Failed to load strategies. Please try again.');
        },
      });
  }

  select(name: string | null): void {
    this._selectedName.set(name);
    this._statistics.set(null);
    this._recentSignals.set([]);
    if (name) {
      this.loadStatistics(name);
      this.loadSignals(name);
    }
  }

  loadStatistics(name: string): void {
    this.statisticsLoading.set(true);
    this.api
      .get<RawStrategyStatistics>(`${API_PATHS.strategies}/${name}/statistics`)
      .pipe(finalize(() => this.statisticsLoading.set(false)))
      .subscribe({
        next: (raw) => this._statistics.set(toStrategyStatistics(raw)),
        error: (err: ApiError) => this.logger.warn('StrategyService: failed to load statistics', { name, status: err.status }),
      });
  }

  loadSignals(name: string, limit = 50): void {
    this.signalsLoading.set(true);
    this.api
      .get<RawStrategySignal[]>(`${API_PATHS.strategies}/${name}/signals`, { limit })
      .pipe(finalize(() => this.signalsLoading.set(false)))
      .subscribe({
        next: (rows) => this._recentSignals.set(rows.map(toStrategySignal)),
        error: (err: ApiError) => this.logger.warn('StrategyService: failed to load signals', { name, status: err.status }),
      });
  }

  loadGlobalRecentSignals(limit = 50): void {
    this.api.get<RawStrategySignal[]>(API_PATHS.strategiesRecentSignals, { limit }).subscribe({
      next: (rows) => this._globalRecentSignals.set(rows.map(toStrategySignal)),
      error: (err: ApiError) => this.logger.warn('StrategyService: failed to load global recent signals', { status: err.status }),
    });
  }

  enable(name: string): void {
    this.runAction(name, 'enable');
  }

  disable(name: string): void {
    this.runAction(name, 'disable');
  }

  pause(name: string): void {
    this.runAction(name, 'pause');
  }

  resume(name: string): void {
    this.runAction(name, 'resume');
  }

  updateConfig(name: string, patch: StrategyConfigPatch): Observable<boolean> {
    return this.api.patch(`${API_PATHS.strategies}/${name}/config`, toRawConfigPatch(patch)).pipe(
      tap(() => {
        // The `'strategy'`/`config_updated` broadcast this call triggers
        // patches the list for every other tab; this tab's own PATCH
        // response only confirms success, so re-fetch this one strategy
        // to reflect it immediately without waiting on the WS round-trip.
        this.refreshOne(name);
        this.notifications.success(`Configuration updated for '${name}'.`);
      }),
      map(() => true),
      catchError((err: ApiError) => {
        this.logger.warn('StrategyService: config update failed', { name, status: err.status });
        this.notifications.error(err.message || `Failed to update configuration for '${name}'.`);
        return of(false);
      }),
    );
  }

  private runAction(name: string, action: StrategyAction): void {
    const key = `${name}:${action}`;
    this._pendingActions.update((set) => new Set(set).add(key));
    this.api
      .post<RawStrategy>(`${API_PATHS.strategies}/${name}/${action}`, {})
      .pipe(
        finalize(() => {
          this._pendingActions.update((set) => {
            const next = new Set(set);
            next.delete(key);
            return next;
          });
        }),
      )
      .subscribe({
        next: (raw) => {
          this.applyStrategy(toStrategy(raw));
          this.notifications.success(`'${name}' ${this.pastTense(action)}.`);
        },
        error: (err: ApiError) => {
          this.logger.warn(`StrategyService: ${action} failed`, { name, status: err.status });
          this.notifications.error(err.message || `Could not ${action} '${name}'.`);
        },
      });
  }

  private refreshOne(name: string): void {
    this.api.get<RawStrategy>(`${API_PATHS.strategies}/${name}`).subscribe({
      next: (raw) => this.applyStrategy(toStrategy(raw)),
      error: (err: ApiError) => this.logger.warn('StrategyService: refreshOne failed', { name, status: err.status }),
    });
  }

  private applyStrategy(strategy: Strategy): void {
    this._strategies.update((list) =>
      list.some((s) => s.name === strategy.name) ? list.map((s) => (s.name === strategy.name ? strategy : s)) : [...list, strategy],
    );
  }

  private pastTense(action: StrategyAction): string {
    switch (action) {
      case 'enable':
        return 'enabled';
      case 'disable':
        return 'disabled';
      case 'pause':
        return 'paused';
      case 'resume':
        return 'resumed';
    }
  }
}
