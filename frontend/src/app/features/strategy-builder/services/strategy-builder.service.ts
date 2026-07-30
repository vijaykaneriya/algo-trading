import { Injectable, computed, inject, signal } from '@angular/core';
import { catchError, finalize, map, of, tap, throwError } from 'rxjs';
import type { Observable } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { NotificationService } from '@core/services/notification.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';
import type { RawStrategy, RawStrategyListResponse, Strategy } from '@features/strategy/models/strategy.model';
import { toStrategy } from '@features/strategy/models/strategy.model';

import type { IndexUnderlying, RawIndexUnderlying } from '@features/strategy-builder/models/index-underlying.model';
import { toIndexUnderlying } from '@features/strategy-builder/models/index-underlying.model';
import type { RawStrategyDefinition, StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import { toRawStrategyDefinition, toStrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { StrategyValidationResult } from '@features/strategy-builder/models/strategy-validation.model';

function definitionOf(strategy: Strategy): StrategyDefinition | null {
  return strategy.builderDefinition ? toStrategyDefinition(strategy.builderDefinition as unknown as RawStrategyDefinition) : null;
}

/**
 * Route-scoped (provided in `StrategyBuilderPageComponent`'s own
 * `providers: [...]`, same reasoning as `OrderCenterService`/
 * `RiskCenterService`). No `RealtimeService` injection — the *existing*
 * `StrategyService` (`features/strategy`) remains the one place
 * `RealtimeService.on('strategy')` is consumed; duplicating that
 * subscription here would mean two services racing to react to the same
 * events for no benefit, since this is a single-operator editing session,
 * not a live monitoring console (see this feature's README).
 *
 * Every write here touches only `builder_definition`/`builder_status` —
 * see `StrategyModel`'s docstring (backend) for why those are kept
 * completely separate from `config`, which the existing Strategy
 * Management Configuration tab still owns exclusively.
 */
@Injectable()
export class StrategyBuilderService {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);

  private readonly _strategies = signal<Strategy[]>([]);
  readonly strategies = this._strategies.asReadonly();

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly lastRefreshedAt = signal<Date | null>(null);

  private readonly _selectedName = signal<string | null>(null);
  readonly selectedName = this._selectedName.asReadonly();

  private readonly _selectedDefinition = signal<StrategyDefinition | null>(null);
  readonly selectedDefinition = this._selectedDefinition.asReadonly();

  private readonly _validation = signal<StrategyValidationResult | null>(null);
  readonly validation = this._validation.asReadonly();
  readonly validating = signal(false);

  readonly selectedStrategy = computed(() => {
    const name = this._selectedName();
    return name ? (this._strategies().find((s) => s.name === name) ?? null) : null;
  });

  /** Builder-authored rows only — `builder_definition !== null` is the authoritative signal, see model docstring. */
  readonly builderStrategies = computed(() => this._strategies().filter((s) => s.builderDefinition !== null));

  /** Instrument Selection & Option Resolution Framework — the supported Underlying dropdown
   * options, loaded once (server-driven, see IndexUnderlyingRegistry backend docstring). */
  private readonly _underlyings = signal<IndexUnderlying[]>([]);
  readonly underlyings = this._underlyings.asReadonly();

  loadUnderlyings(): void {
    this.api
      .get<RawIndexUnderlying[]>(API_PATHS.instrumentUnderlyings)
      .pipe(
        map((raw) => raw.map(toIndexUnderlying)),
        catchError((err: ApiError) => {
          this.logger.warn('StrategyBuilderService: failed to load underlyings', { status: err.status });
          return of([]);
        }),
      )
      .subscribe((underlyings) => this._underlyings.set(underlyings));
  }

  refresh(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api
      .get<RawStrategyListResponse>(API_PATHS.strategies)
      .pipe(
        tap((response) => this._strategies.set(response.strategies.map(toStrategy))),
        catchError((err: ApiError) => {
          this.logger.warn('StrategyBuilderService: failed to load strategies', { status: err.status });
          this.error.set('Failed to load strategies. Please try again.');
          return of(undefined);
        }),
        finalize(() => this.loading.set(false)),
      )
      .subscribe(() => this.lastRefreshedAt.set(new Date()));
  }

  select(name: string | null): void {
    this._selectedName.set(name);
    this._validation.set(null);
    const strategy = name ? this._strategies().find((s) => s.name === name) : null;
    this._selectedDefinition.set(strategy ? definitionOf(strategy) : null);
  }

  createStrategy(name: string, description: string | null, category: string, definition: StrategyDefinition): Observable<Strategy> {
    return this.api
      .post<RawStrategy>(API_PATHS.strategies, { name, description, category, definition: toRawStrategyDefinition(definition) })
      .pipe(
        map(toStrategy),
        tap(() => {
          this.notifications.success(`Strategy '${name}' created.`);
          this.refresh();
        }),
        catchError(this.handleError('create strategy')),
      );
  }

  saveDefinition(name: string, definition: StrategyDefinition): Observable<Strategy> {
    return this.api.put<RawStrategy>(`${API_PATHS.strategies}/${name}/definition`, { definition: toRawStrategyDefinition(definition) }).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success('Draft saved.');
        this.upsertLocal(strategy);
        this._validation.set(null); // the definition just changed — any prior validation result is stale
      }),
      catchError(this.handleError('save the draft')),
    );
  }

  /**
   * `POST /strategies/{name}/validate` sets `builder_status=VALIDATED`
   * server-side on success (`StrategyRegistryService.validate()`), but
   * the response body is only the validation result, not the updated
   * strategy — refresh() afterward so `selectedStrategy().builderStatus`
   * (and therefore the Mark Ready/Publish button gating) reflects that
   * without this service guessing/duplicating the backend's own rule.
   */
  validate(name: string): Observable<StrategyValidationResult> {
    this.validating.set(true);
    return this.api.post<StrategyValidationResult>(`${API_PATHS.strategies}/${name}/validate`, {}).pipe(
      tap((result) => {
        this._validation.set(result);
        this.refresh();
      }),
      finalize(() => this.validating.set(false)),
      catchError(this.handleError('run validation')),
    );
  }

  markReady(name: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/mark-ready`, {}).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success('Marked as Ready.');
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('mark this strategy Ready')),
    );
  }

  publish(name: string, changeNote?: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/publish`, { change_note: changeNote ?? null }).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success(`Published version ${strategy.version}.`);
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('publish this strategy')),
    );
  }

  /** "Deploy to Paper" — reuses the backend's existing enable() transition. See StrategyModel/README: only `isRegistered` strategies actually generate signals. */
  deploy(name: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/deploy`, {}).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success(
          strategy.isRegistered ? 'Deployed to Paper.' : 'Deployed to Paper — not yet generating signals (no backend engine class registered for this strategy).',
        );
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('deploy this strategy')),
    );
  }

  /** Same `POST /strategies/{name}/pause` the existing Strategy Management page already uses — made builder-status-aware in Step S1 without changing its contract (see `api/v1/routes/strategy.py::pause_strategy`'s own comment). */
  pause(name: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/pause`, {}).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success('Paused.');
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('pause this strategy')),
    );
  }

  resume(name: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/resume`, {}).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success('Resumed.');
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('resume this strategy')),
    );
  }

  archive(name: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/archive`, {}).pipe(
      map(toStrategy),
      tap((strategy) => {
        this.notifications.success('Archived.');
        this.upsertLocal(strategy);
      }),
      catchError(this.handleError('archive this strategy')),
    );
  }

  clone(name: string, newName: string): Observable<Strategy> {
    return this.api.post<RawStrategy>(`${API_PATHS.strategies}/${name}/clone`, { new_name: newName }).pipe(
      map(toStrategy),
      tap(() => {
        this.notifications.success(`Cloned to '${newName}'.`);
        this.refresh();
      }),
      catchError(this.handleError('clone this strategy')),
    );
  }

  deleteStrategy(name: string): Observable<void> {
    return this.api.delete<{ deleted: boolean; name: string }>(`${API_PATHS.strategies}/${name}`).pipe(
      tap(() => {
        this.notifications.success(`'${name}' deleted.`);
        if (this._selectedName() === name) this.select(null);
        this.refresh();
      }),
      map(() => undefined),
      catchError(this.handleError('delete this strategy')),
    );
  }

  /**
   * Applies a freshly-mutated `Strategy` row (e.g. from a Version
   * Restore/Rollback response, which VersionService owns) directly into
   * local state. Used instead of `select(name)` for that case: `select()`
   * reads `_strategies()` synchronously, which is still the pre-mutation
   * snapshot until a subsequent `refresh()` call resolves — using the
   * response object directly avoids that race entirely.
   */
  upsertLocal(strategy: Strategy): void {
    this._strategies.update((current) => current.map((s) => (s.name === strategy.name ? strategy : s)));
    if (this._selectedName() === strategy.name) this._selectedDefinition.set(definitionOf(strategy));
  }

  /** Call after any action that changes the selected strategy's definition outside of `saveDefinition()` (e.g. Restore/Rollback) — a prior `/validate` result no longer describes the current rules. */
  invalidateValidation(): void {
    this._validation.set(null);
  }

  private handleError(action: string) {
    return (err: ApiError) => {
      this.logger.warn(`StrategyBuilderService: failed to ${action}`, { status: err.status });
      this.notifications.error(err.message || `Failed to ${action}.`);
      return throwError(() => err);
    };
  }
}
