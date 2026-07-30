# features/decision-center

Frontend Step 9's Decision Center — an operational audit console over the Decision Engine's real, in-memory-only data. Reuses `ApiService`/`API_PATHS` for REST. Deliberately does **not** touch `RealtimeService` — see Gap Analysis #3. Never calculates, approves, or rejects a decision; every number on screen either comes straight from the backend or is disclosed as a best-effort, sample-based estimate.

## Gap Analysis (as of this step)

| # | Question | Answer |
|---|---|---|
| 1 | Existing Decision Center functionality | None — `NavigationMenuService` had no `decisions` entry at all. |
| 2 | Backend APIs | `GET decision/current`, `GET decision/history?limit=`, `GET decision/config` (real, working — `api/v1/routes/decision.py`). `GET risk/history`, `GET execution/history` (real, but structurally uncorrelated to a decision — no shared ID). `GET audit/logs?entity_type=Decision` (real call, correctly always empty — see below). |
| 3 | WebSocket topics | None reach the browser for decisions. Re-verified directly against every `ConnectionManager`/broadcast call site in the backend — only `strategy.py` and `market_data.py` ever call it. `'risk'`/`'execution'` aren't broadcast either, so there was nothing to gain by subscribing to them as a fallback. |
| 4 | Decision persistence | None — `DecisionCache` is an in-process `deque`, capped at `history_max_size` (~100), lost on every backend restart. |
| 5 | Decision ID | Does not exist on `DecisionResultResponse`. `toDecisionKey()` (`instrument::decisionTimestamp`) is used everywhere a stable key is needed instead. |
| 6 | Reusable components | `Badge`, `Card`, `Button`, `EmptyState`, `ErrorState`, `SkeletonLoader`, `PageContainer`, `StatusIndicator`, plus the `ConfirmDialog` *pattern* (cloned, not imported, for the detail dialog) — all reused as-is. No generic data-table/pagination/column-visibility existed anywhere in the frontend — all built feature-scoped here. |
| 7 | Reusable services | `ApiService`, `AuthService`/`authGuard`, `LoggerService`, `NotificationService`. **Not** `RealtimeService` — see #3. |

## Known data gaps — read before trusting a number on screen

**Always unavailable, no backend source exists at all:**
- **Total Decisions (lifetime)** — no persistence; history resets on every backend restart and is capped at ~100 entries.
- **Pending / Queue Depth** — `DecisionStatus` only has `APPROVED | REJECTED | WAIT | HOLD`; no queue concept exists anywhere in the backend.
- **Average Decision Latency** — `DecisionResultResponse` carries a single `decision_timestamp`; no paired "signal received at" timestamp is ever returned, so there's nothing to subtract.
- **Decision Engine Health** — no `/decision/health` endpoint exists.
- **Logs tab** — no decision-specific logs endpoint exists; the tab is a static disabled panel, no API call is attempted.
- **Matched / rejected / missing-conditions breakdown** — `DecisionPipeline.run()` short-circuits on the first failing rule, so `decision_reasons` is confirmed to always be exactly one string. There is no itemized rule-by-rule breakdown to show, on approval or rejection.
- **Execution queue position / broker availability** — no such fields exist on `ExecutionResultResponse`, even when a correlated execution is found.

**Real, but only a sample — capped at `HISTORY_FETCH_LIMIT` (~100) and reset on backend restart:**
Today's Decisions, Approved, Rejected, Wait/Hold, Approval Rate, Average Confidence Score — every one of these is computed client-side (`computeSummary()`) from whatever `/decision/history` currently holds, never a lifetime figure. Labeled accordingly on each card.

**Real, but best-effort correlated — never an authoritative link:**
There is no shared ID anywhere in the backend linking a `Decision` to the `RiskDecisionResponse` or `ExecutionResultResponse` it produced. `decision-correlation.util.ts` matches:
- **Risk** — by **timestamp proximity only** (±`RISK_CORRELATION_WINDOW_SECONDS`, 10s) — `RiskDecisionResponse` carries no symbol or strategy field at all, so time is the only signal available.
- **Execution** — by **symbol + a forward time window** (`EXECUTION_CORRELATION_WINDOW_SECONDS`, 30s after the decision) — `ExecutionResultResponse.symbol` makes this a meaningfully stronger heuristic than Risk's, though still not verified.
- Both are only ever attempted for `APPROVED` decisions (`not-attempted` otherwise), and every tab that shows a match discloses this in a visible banner.
- **Timeline** composes both matches into one chronological list — same disclosure, escalated wording, since it stacks two independent guesses.

**Real, and correctly always empty today:** the Audit Trail tab calls `GET audit/logs?entity_type=Decision` — a genuinely working, correctly-scoped endpoint. Grepping every `PersistenceService`/audit call site confirms `DecisionEngine.evaluate()` never writes to it, so `[]` is the expected, correct response — not a broken feature. The tab explains this rather than showing a generic "nothing here yet."

**Pagination is client-side only** — `/decision/history` has no `offset`/cursor parameter. Do not "fix" `DecisionPaginationComponent` to call the backend with a page/offset param; there isn't one to call.

## Architecture

```
DecisionCenterComponent (page)
        │  reads DecisionService only
        ▼
DecisionService (route/component-scoped, like StrategyService)
  current, history, config, filters, selectedKey,
  riskHistory, executionHistory, auditEntries, strategySnapshot
  (the last four are LAZY — fetched only when their tab is first opened)
        │
        ├──▶ ApiService ──▶ GET decision/current   ┐
        ├──▶ ApiService ──▶ GET decision/history    ├─ polled on a timer
        ├──▶ ApiService ──▶ GET decision/config      (DEFAULT_POLL_INTERVAL_MS)
        ├──▶ ApiService ──▶ GET risk/history        ─┐
        ├──▶ ApiService ──▶ GET execution/history     ├─ lazy, on tab open
        ├──▶ ApiService ──▶ GET audit/logs            │
        ├──▶ ApiService ──▶ GET strategies/{name}    ─┘
        │
        ✕  no RealtimeService.on(...) subscription anywhere in this feature
```

`DecisionService` is provided in `DecisionCenterComponent`'s own `providers: [...]` — its poll timer starts when the route activates and stops via `ngOnDestroy` when the operator navigates away, exactly like `StrategyService`/`MarketWatchService`. Unlike those two, **it injects no `RealtimeService`** — there is no `'decision'` WebSocket category, and per the approved "frontend-only, honest gaps" scope, none was added, since nothing in the backend would ever publish to it.

## Data flow

1. `refresh()` fetches `decision/current` + `decision/history` in parallel (per-section error isolation, same pattern as `MarketWatchService.fetchSection`), on a timer (`autoPollEnabled`/`pollIntervalMs`, default 10s) — the only "live-ish" mechanism this feature has, and the header says so explicitly rather than implying real-time updates.
2. Every filter/sort/paginate/export operation runs client-side over whatever `history` currently holds — `filteredHistory` (service, filters) → sort + paginate (table, presentation-local, same discipline `InstrumentTableComponent` uses for sort alone).
3. Opening the detail dialog does **not** eagerly fetch Risk/Execution/Audit/Strategy data. Each tab is lazy: `DecisionDetailDialogComponent` emits `tabActivated` on every switch, and `DecisionCenterComponent` calls the matching `ensure*Loaded()` method on `DecisionService` the first time that tab is opened for the session (a boolean guard per data source, same shape as `StrategyService`'s `strategyTopicSubscribed`).
4. `correlatedRisk`/`correlatedExecution`/`timelineEntries` are `computed()` signals — they automatically recompute whenever `selectedDecision`, `riskHistory`, or `executionHistory` change, with no manual wiring needed in the dialog.

## Components

| Component | Responsibility |
|---|---|
| `DecisionCenterComponent` | Page composition + orchestrating lazy tab fetches — no business logic |
| `DecisionCenterHeaderComponent` | The one honest "how live is this" indicator + manual refresh + auto-poll toggle |
| `DecisionSummaryCardsComponent` / `DecisionSummaryCardComponent` | All 10 spec cards, always rendered — 6 real-sample, 4 visibly-disabled "Not available" |
| `DecisionToolbarComponent` / `DecisionColumnVisibilityComponent` | Search, status/strategy/underlying filters, reset, CSV export, column show/hide |
| `DecisionTableComponent` / `DecisionPaginationComponent` | Sortable, sticky-header, client-side-paginated table |
| `DecisionStatusBadgeComponent` / `ConfidenceBadgeComponent` | Tone-mapped badges, reused across the table and every tab |
| `DecisionCenterFooterComponent` | Last-refreshed + read-only `DecisionConfig` snapshot |
| `DecisionDetailDialogComponent` | Bootstrap-modal-markup dialog (no ng-bootstrap) + 8-tab nav strip, purely presentational |
| `OverviewTabComponent` | Fields already on the selected decision — no extra call |
| `DecisionDetailsTabComponent` | Full field dump + configured scoring weights as reference |
| `StrategyTabComponent` | Cross-links to the strategy's *current* state via the existing Strategy Management endpoint |
| `RiskEvaluationTabComponent` | Best-effort time-only correlated risk check, disclosed prominently |
| `ExecutionReadinessTabComponent` | Best-effort symbol+time correlated execution result, disclosed prominently |
| `AuditTrailTabComponent` | Real, correctly-scoped, correctly-always-empty audit query |
| `LogsTabComponent` | Static honest-empty — no endpoint exists |
| `TimelineTabComponent` | Composite of the above three, escalated disclosure |

## Extension points — what changes when a backend gap closes

- **A `'decision'` WebSocket category**: only `DecisionService`'s constructor (add a `RealtimeService.on('decision')` subscription, same shape as `StrategyService`'s) and `RealtimeEventCategory`'s union (`core/realtime/models/realtime-event.model.ts`) need to change. No component changes.
- **Decision persistence / a real statistics endpoint**: only `decision-summary.model.ts`/`decision-summary.util.ts` and the 4 "unavailable" cards in `decision-summary-cards.component.html` need to change — flip them to `real-approx` (or a new `'real'` state) and wire the new endpoint into `DecisionService`.
- **Decision audit writes**: nothing to change at all — `AuditTrailTabComponent` already renders real rows the moment `GET audit/logs?entity_type=Decision` starts returning them.
- **A real decision ID**: `toDecisionKey()` in `decision.model.ts` is the only place identity is derived; swapping it to use a real `id` field is a one-function change, everything downstream (`selectedKey`, table row tracking, the dialog) keeps working unchanged.
- **A correlation ID linking Decision → Risk → Execution → Trade**: `decision-correlation.util.ts`'s `findRiskCorrelation`/`findExecutionCorrelation` are the only places the best-effort heuristics live — replacing them with an exact-ID lookup removes the "best-effort" disclosure banners in the Risk/Execution/Timeline tabs and nothing else.
- **The disabled `/risk` nav placeholder** (`NavigationMenuService`) is a separate, future, full Risk Management module — it is **not** superseded by this feature's Risk Evaluation tab, which is decision-scoped and best-effort by design. Don't remove that placeholder thinking this feature replaced it.
