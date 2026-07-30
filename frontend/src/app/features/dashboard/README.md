# features/dashboard

Frontend Step 4's operational command-center — the route every authenticated session lands on (`''` redirects to `/dashboard`). An **operational monitoring dashboard**, not an analytics page: it shows the platform's current status, not historical charts to explore.

## Architecture

```
DashboardComponent (route: /dashboard, providers: [DashboardService])
    │  injects, derives presentation-only computed signals, composes sections
    ▼
DashboardService (route-scoped — see "Why route-scoped" below)
    │  owns every raw data signal + the auto-refresh timer
    ▼
ApiService → authTokenInterceptor → errorInterceptor → HttpClient → Backend (12 GET endpoints, 2 POST actions)
```

`DashboardComponent` does no fetching and no business logic — it reads `DashboardService`'s signals, derives *presentation* values from them (which `StatusTone` a label gets, a `"3/6 monitors running"` summary string), and composes the section components below with those. Every actual HTTP call lives in `DashboardService`; every number on screen traces back to a specific, verified backend field (see `models/` — every model's docstring names the exact backend schema class it was checked against).

## Component responsibilities

Five atomic, reusable cards — not eight near-duplicates (the spec's `StatisticCard`/`TradeSummaryCard`/`PositionSummaryCard` are all structurally "a label + a number", so `MetricCard` covers all three; see that component's own docstring):

| Component | Job |
|---|---|
| `StatusCardComponent` | Top-row tile: icon + title + `StatusIndicator` (tone + label) + optional detail line |
| `MetricCardComponent` | Label + one big formatted number (currency/percentage/number), optionally tone-colored — every numeric tile in rows 2–3 |
| `HealthCardComponent` | One compact row in the System Health grid: icon + label + status badge |
| `EventCardComponent` | One row in Recent System Events: severity-toned `StatusIndicator` + humanized action + entity/actor/relative-time |
| `QuickActionCardComponent` | One big icon-over-label tile, wrapping `ButtonComponent` (loading/disabled/double-submit-prevention come free) |

Section components compose those atoms and own their own loading/error/empty presentation:

| Component | Composes | Data source |
|---|---|---|
| `SystemHealthComponent` | 10× `HealthCard` in a grid | `orchestratorHealth()` + a `backendReachable` input — see "The System Health mapping" below |
| `RecentTradesComponent` / `RecentOrdersComponent` | A Bootstrap table (skeleton while loading, `ErrorState` with retry on failure, `EmptyState` when empty) | `recentTrades()` / `recentOrders()` |
| `RecentEventsComponent` | A list of `EventCard` | `recentEvents()` |
| `QuickActionsComponent` | 5× `QuickActionCard` | `orchestratorStatus()?.state` (to enable/disable Pause vs. Resume) |
| `DashboardToolbarComponent` | Refresh button, auto-refresh switch, interval `<select>`, `RefreshIndicatorComponent` | `loading()`/`lastRefreshedAt()`/`autoRefreshEnabled()`/`refreshIntervalMs()` |
| `PnlTrendChartComponent` / `TradeDistributionChartComponent` / `OrderStatusChartComponent` | `EChartComponent` (the one place `echarts` is imported anywhere in this app) | see "Charts" below |

None of these know what a "trade" or "order" *means* beyond the field names on their inputs — they're pure presentation, same rule `shared/components` already follows.

## Refresh strategy

`DashboardService.refresh()` fires all 12 GET requests **in parallel** (`forkJoin`), each wrapped so an individual failure can't blank out the rest of the page:

```ts
private fetchSection<T>(section, path, target: WritableSignal<T>, failed: Set<DashboardSection>, query?) {
  return this.api.get<T>(path, query).pipe(
    tap((value) => target.set(value)),
    catchError((error) => { failed.add(section); return of(undefined); }), // never propagates
  );
}
```

A failing section is recorded in `failedSections` (a `Set<DashboardSection>`) and its signal is simply **not** overwritten — on first load it stays at its `null`/`[]` default; on a later failed refresh it keeps the last known-good value rather than flashing empty. `RecentTradesComponent` etc. read `failedSections().has('recentTrades')` to show an `ErrorState` with a working retry button instead.

**Auto-refresh** is a `setInterval` set up (and torn down) inside a constructor `effect()` that reads `autoRefreshEnabled`/`refreshIntervalMs` — changing either signal tears down the old timer and starts a new one. Manual refresh (`refresh()`), the interval, and the toolbar's Refresh button all call the exact same method — there's only one refresh path.

**Why `DashboardService` is route-scoped, not `providedIn: 'root'`**: a root singleton's timer would keep polling the backend forever in the background even after the user navigated away from the dashboard (there's nowhere else to navigate to yet, but there will be). Instead it's provided in `DashboardComponent`'s own `providers: [DashboardService]`, so Angular creates a fresh instance when the route activates and calls its `ngOnDestroy()` (which clears the timer) when it deactivates.

**WebSocket-readiness (not implemented — prepared for)**: every data signal is a plain `WritableSignal<T>`, written to from exactly one place per signal (`fetchSection`'s `tap()`, or `postOrchestratorAction`'s `tap()` for the two quick actions). A future WebSocket integration only needs to call the same `.set()` (or a new push-update method following the identical shape) — nothing about `DashboardComponent` or any section component needs to change, since they already only ever read signals, never poll or fetch themselves.

## State management

Signals only — no RxJS `Subject`/`BehaviorSubject` anywhere in this feature, per the spec's own "avoid unnecessary RxJS state" rule. RxJS appears only where it's the right tool: `HttpClient`'s `Observable` return type (genuinely async, one-shot) and `forkJoin`/`catchError`/`tap` to compose the 12 parallel requests. Every derived value (`pendingOrdersCount`, `netPnlTone`, `engineSummary`, ...) is a `computed()`, so it only recalculates when a signal it actually reads changes, and is auto-memoized by Angular — no manual memoization needed.

## API integration

12 GET endpoints + 2 POST actions, every one verified against the actual backend route/schema source (not assumed — see each model file's docstring for which backend file it was checked against):

`orchestrator/status`, `orchestrator/health`, `market/status`, `context/session`, `broker/wallet`, `broker/pnl`, `broker/open-positions`, `trade/open`, `broker/orders`, `trades/history`, `orders/history`, `audit/logs`, plus `POST orchestrator/pause` / `POST orchestrator/resume` (Quick Actions — genuinely wired, not placeholders; only "Emergency Stop" and "View Logs" stay disabled, per the spec's own scope).

**One honest reframing, documented where it happens**: the spec's Row 2 asks for "Daily Profit / Daily Loss" — the backend has no such split (`PnLResponse` tracks `realised_pnl`/`unrealised_pnl`/`net_pnl` instead). The dashboard shows the real fields under those names rather than fabricating a profit/loss split that doesn't exist server-side.

**The System Health mapping** (`SystemHealthComponent`): `GET orchestrator/health`'s `monitors` dict covers Scanner/Order/Trade Engine directly and Strategy Engine via the `decision` monitor flag (the backend's `DecisionMonitor` wraps the signal/strategy engine together with the decision engine — there's no separate signal-engine flag). Risk Engine has no liveness signal anywhere in this response, and this step doesn't add a 13th API call just to populate one dot — it shows `'Unknown'` rather than invent a status.

**"Today's P&L Trend"**: the backend has no intraday mark-to-market time-series endpoint. `PnlTrendChartComponent` plots cumulative realized P&L across today's completed trades in exit order instead — real numbers, honestly reframed, not invented data points (see that component's own docstring).

## Charts

Exactly the three the spec asks for, no more — "operational information has higher priority" than charts. All three go through one shared `EChartComponent` wrapper (`features/dashboard/components/echart/`), the only place `echarts` (~1MB) is imported anywhere in this app:

- Lazy-loaded via `await import('echarts')` inside `ngAfterViewInit`, not a top-level import — a session that never scrolls to the charts never pays for the library, matching this app's established `provideAnimationsAsync()`-style "pay only if you use it" convention.
- Re-initializes (dispose + `echarts.init()`) only on a **theme** change (ECharts has no live theme-swap API); every other option/data change just calls `setOption()` on the existing instance, so a 30-second auto-refresh doesn't throw away and rebuild the chart each time.
- A `ResizeObserver` calls `chart.resize()` — charts stay correctly sized through sidebar collapse/expand and viewport resizes.
- `:host { display: block; }` — the same "custom element defaults to `display: inline`" fix `HeaderComponent`/`SidebarComponent`/`FooterComponent` needed in Frontend Step 2, without which the chart has no real width to measure.

## Extension points — how future modules integrate

- **Market, Scanner, Strategy, Risk, Trades, Portfolio, Reports pages** (all explicitly out of scope for this step) each become their own `features/<name>/` route, exactly like this one — none of them touch `DashboardComponent` or `DashboardService`. A future page that wants a "back to dashboard" link or a shared metric just imports the specific card component it needs (`MetricCardComponent`, `StatusCardComponent`, etc. have zero dashboard-specific coupling) or promotes it to `shared/components` if it turns out to be reused, rather than this dashboard reaching out to them.
- **A future "View Logs" page**: `QuickActionsComponent`'s View Logs button is a real, disabled `QuickActionCardComponent` today — wiring it later is enabling the button and adding a `routerLink`, not building new UI.
- **WebSocket push updates**: see "Refresh strategy" above — the signal-per-section shape already accommodates a push source instead of (or alongside) polling.
- **New system-health tiles**: add an entry to `SystemHealthComponent`'s `items` computed — the grid and `HealthCardComponent` need no changes.
- **New Quick Actions**: add a `QuickActionCardComponent` + an output to `QuickActionsComponent`, following the Pause/Resume pattern (a real backend action) or the Emergency Stop/View Logs pattern (permanently disabled until something exists to wire it to).
