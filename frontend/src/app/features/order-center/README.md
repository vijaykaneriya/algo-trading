# features/order-center

Frontend Step 11's Order Management Center — an operational monitoring/audit console over the Order Execution Engine. Reuses `ApiService`/`API_PATHS` for REST, `OrderSide`/`OrderStatus`/`OrderType` from `features/dashboard`, and `DecisionPaginationComponent`/the shared `csv-export.utils.ts` extracted from `features/decision-center`. Deliberately does **not** touch `RealtimeService` — see Gap Analysis #3. Never executes, validates, or routes an order — every mutating action (Cancel) is a real, confirm-gated call straight through to the backend's own authority, never a frontend-computed decision.

## Gap Analysis (as of this step)

| # | Question | Answer |
|---|---|---|
| 1 | Existing Order Center functionality | None — `NavigationMenuService` had a disabled `orders` placeholder, now flipped on in place. |
| 2 | Backend APIs | `POST execution/execute` (not called by the UI — fires real side effects), `GET execution/orders` (unbounded, in-memory), `GET execution/history?limit=` (bounded, in-memory), `GET execution/{trade_id}` (404 if untracked), `POST execution/cancel` (real, working — can return a real 400). `GET orders/history?symbol=&limit=` (DB-persisted, the primary source). `GET broker/mode` (already consumed by Dashboard). `GET audit/logs?entity_type=Order` (real, and richer than either prior feature's audit tab — 4 real action types). |
| 3 | WebSocket topics | None reach the browser for orders. `'order'`/`'broker'` are already valid strings in `RealtimeEventCategory`'s type union — but grepping every `.broadcast(` call site in the backend confirms nothing ever sends to them. This feature injects no `RealtimeService`, same reasoning as `DecisionService`/`RiskCenterService`. |
| 4 | Order data model | `OrderModel` (the DB table backing `/orders/history`) has **no `trade_id` column, only `broker_order_id`** — confirmed directly against `infrastructure/database/models/trading.py`. This reshaped the enrichment design entirely: a selected row can never call `GET /execution/{trade_id}` directly, since there's nothing to put in the URL (see Data flow §3). |
| 5 | Reusable components | `Badge`, `Button`, `EmptyState`, `ErrorState`, `SkeletonLoader`, `PageContainer`, `StatusIndicator`, `ConfirmDialog` (used directly). `DecisionPaginationComponent` (from `decision-center`) reused directly a third time — its footer's item-count label was hardcoded to `"decisions"` until this step, silently mislabeling Risk Center's Violations table too; it now takes an `itemLabel` input (`decisions`/`violations`/`orders`), fixed for all three callers in the same pass. |
| 6 | Reusable DTOs | `OrderSide`/`OrderStatus`/`OrderType` (from `dashboard/models/broker.model.ts` — the same backend enums; `BrokerOrder` itself is a *different* endpoint's shape, `/broker/orders`, not used here). `csv-export.utils.ts` (newly extracted to `shared/utilities/` in this step's Phase 0, from Decision Center's and Risk Center's previously-duplicated local copies — all three features' exports now share one implementation). |
| 7 | What was missing | Everything order-domain-specific: order/execution-detail models, the `broker_order_id` correlation utility, every component the spec's module layout calls for, and the Cancel confirm-gated flow (cloning `RiskCenterService.submitConfigUpdate()`'s discipline: the caller confirm-gates, the service never assumes). No Modify UI exists anywhere — not even a disabled button — since no backend route or engine method for it exists at all. |

## Known data gaps — read before trusting a number on screen

**Always unavailable, no backend source exists at all:**
- **Modify Order** — no route, no `OrderExecutionEngine` method (`execute`/`cancel`/`get_execution`/`get_all_orders`/`get_history`/`mark_timeout`/`refresh` is the complete list). The single disclosure point is a one-line note on the Overview tab; no disabled button or route exists to gate, since there is nothing to gate.
- **Discrete lifecycle event log** — `VALID_PHASE_TRANSITIONS` is enforced in code but never persisted per-transition. Only 3 real milestone timestamps survive (`submitted_at`/`accepted_at`/`completed_at`) plus the current `phase`/`status` — no "Risk Approved"/"Broker Accepted"/"Exchange Accepted"/"Queued" events exist anywhere, ever, even best-effort.
- **Queued / Expired order statuses** — confirmed absent from the `OrderStatus` enum entirely (10 real values, no `QUEUED`, no `EXPIRED`). Their summary cards always render `unavailable`, never a fabricated `0`.
- **Exchange Order ID, raw API Response, distinct Acknowledgement Time, Broker Metadata, execution latency, slippage** — none of these fields exist on `ExecutionResultResponse` or the domain entity behind it.
- **Decision ID / Risk Profile correlation** — `trade_id` is Order Execution's own generated ID (unrelated to Decision Center's), and `risk_metadata: dict` is an opaque passthrough nothing ever reads back.
- **Order-specific logs endpoint** — no such route exists in the backend.

**Real, but under-serialized by the response schema — not missing data, a response-shape gap:**
- `OrderHistoryResponse` (the `/orders/history` primary source) returns exactly 8 fields. `OrderModel` itself also stores `order_type`, `strategy_name`, `limit_price`, `filled_quantity`, `filled_at`, `rejection_reason` — verified present in the table definition, none reach this response. The Order Table shows these dimmed with a tooltip explaining why, never fabricated. **These same fields become real again in the Execution tab** if enrichment finds a `broker_order_id` match, since `ExecutionResultResponse` does carry them — that asymmetry is disclosed once (in the table), not hidden.

**Real, best-effort correlated — genuinely stronger than Decision Center's own correlation, still disclosed as non-authoritative:**
- **Execution / Lifecycle / Timeline tabs** — matched by an *exact* `broker_order_id` field match against the full, unbounded `GET /execution/orders` set (`utils/order-execution-correlation.util.ts::findByBrokerOrderId()`), not a fuzzy time-window guess. Still disclosed as best-effort in every tab that uses it: the match source is in-memory-only and may simply be gone after a backend restart, even for an order that's completely real in `/orders/history`. Confirmed live during this step's browser verification: a freshly-placed LIMIT order's `/orders/history` row still showed `PENDING` while its live `/execution/orders` match had already progressed to `phase: COMPLETED, status: TIMEOUT` — exactly the kind of staleness this correlation exists to surface, not hide.

**Real and genuinely rich — the one view backed by durable storage:**
- **Audit tab** — `GET audit/logs?entity_type=Order` shows all 4 real action types (`ORDER_PLACED`, `ORDER_REJECTED`, `ORDER_MODIFIED`, `ORDER_CANCELLED`) — richer than either Decision Center's or Risk Center's own audit tab. `record_order()` (called from both `/execute` and `/cancel`) always writes an order row + a `PLACED`/`REJECTED` audit action; `/execute` additionally logs `ORDER_MODIFIED` when the result isn't yet terminal, and `/cancel` additionally logs `ORDER_CANCELLED` — so a single cancel call can produce two audit rows. The tab explicitly clarifies that `ORDER_MODIFIED` here means "the execution result changed mid-flight," not a user-facing modify action, so the label can't be mistaken for the (nonexistent) Modify capability.

## Architecture

```
OrderCenterComponent (page)
        │  reads OrderCenterService only
        ▼
OrderCenterService (route/component-scoped, like DecisionService/RiskCenterService)
  orders, executionSample, brokerMode
  (polled on a timer)
  auditEntries
  (LAZY — fetched only when the Audit tab is first activated)
  enrichment
  (fetched on row selection, not tied to the poll — scan-then-recheck, see Data flow §3)
        │
        ├──▶ ApiService ──▶ GET orders/history?symbol=&limit=   ┐
        ├──▶ ApiService ──▶ GET execution/history?limit=          ├─ polled (DEFAULT_POLL_INTERVAL_MS)
        ├──▶ ApiService ──▶ GET broker/mode                     ─┘
        ├──▶ ApiService ──▶ GET audit/logs?entity_type=Order    ─── lazy, on Audit tab activation
        ├──▶ ApiService ──▶ GET execution/orders                ─── on row selection (enrichment scan)
        ├──▶ ApiService ──▶ GET execution/{trade_id}            ─── Recheck button, once a trade_id is known
        ├──▶ ApiService ──▶ POST execution/cancel               ─── mutating, confirm-gated
        │
        ✕  no RealtimeService.on('order'/'broker') subscription anywhere in this feature
```

## Data flow

1. `refresh()` fetches `orders/history` + `execution/history` (bounded sample, for the two Average-time cards only) + `broker/mode` in parallel (per-section error isolation, same pattern as `DecisionService.refresh()`/`RiskCenterService.refresh()`), on a timer — the only "live-ish" mechanism this feature has, disclosed honestly in the header rather than implying real-time updates.
2. `avgExecutionTimeSeconds`/`avgFillTimeSeconds` are `computed()` signals derived purely from the polled `executionSample` — no extra network calls; entries missing a timestamp are skipped, never coerced into `NaN`.
3. **Row selection → enrichment (the scan-then-recheck design)**: `OrderModel` has no `trade_id` column, only `broker_order_id` — so a freshly-selected `/orders/history` row can never directly call `GET /execution/{trade_id}`. `loadEnrichmentFor(order)` instead fetches the full, unbounded `GET /execution/orders` set and scans client-side for an entry whose `broker_order_id` matches. Only once that scan yields a real `trade_id` does the cheap `recheckEnrichment(tradeId)` — wired to each best-effort tab's "Recheck" button — become available, calling `GET /execution/{trade_id}` directly. `select(null)`/`clearEnrichment()` reset on deselection.
4. **Cancel flow**: the Cancel button in `OrderDetailDialogComponent`'s footer is shown only when `isCancellable(order.status)` (a UX nicety, not an authority boundary — the backend can and does still reject with a 400 even for a status this frontend considered eligible) **and** enrichment has resolved a real `trade_id` (Cancel needs one to call the backend at all). Clicking opens a nested `ConfirmDialogComponent` with a dynamically-built message; only on `confirmed` does the dialog emit `cancelConfirmed(tradeId)`, which the page wires to `OrderCenterService.cancelOrder()`. Success: toast + `refresh()`. A 400 (e.g. the order already progressed past a cancellable state, as confirmed live during this step's testing): toast with the backend's real error message, state left untouched, dialog stays open.

## Components

| Component | Responsibility |
|---|---|
| `OrderCenterComponent` | Page composition, dialog wiring — no business logic |
| `OrderCenterHeaderComponent` | The one honest "how live is this" indicator + manual refresh + auto-poll toggle |
| `OrderSummaryCardsComponent` / `OrderSummaryCardComponent` | All 14 spec cards, always rendered — 3-state primitive (real / real-derived / unavailable) |
| `OrderCenterToolbarComponent` | Debounced symbol search (server param) + debounced free-text search (client) + status filter + CSV export |
| `OrderTableComponent` / (reused) `DecisionPaginationComponent` | Sortable, CSS-only-resizable, client-side-paginated table; local sort/pagination signals, not the service |
| `OrderStatusBadgeComponent` | Tone-mapped status badge, reused by the table, the Overview tab, and (for the live execution status) the Execution tab |
| `OrderCenterFooterComponent` | Last-refreshed + broker mode + poll interval |
| `OrderDetailDialogComponent` | 7-tab nav-tabs dialog + the Cancel confirm-gate (a nested `ConfirmDialogComponent`) — the only place a mutating action is initiated |
| `OverviewTabComponent` | Core `/orders/history` fields + the single Modify-unsupported disclosure line |
| `LifecycleTabComponent` | Real milestone timestamps + current phase/status, explicit no-discrete-events disclosure |
| `BrokerDetailsTabComponent` | Real `broker_order_id` + broker mode; honest-unavailable exchange/API/ack-time/metadata fields |
| `ExecutionTabComponent` | Full `ExecutionDetail` (including the live `status`, distinct from the Overview tab's placement-time snapshot) when matched, best-effort banner, Recheck button |
| `TimelineTabComponent` | Composes `placed_at` + the 3 real timestamps into a chronological list, same escalated-disclosure style as Decision Center's Timeline tab |
| `AuditTabComponent` | Real, positively-framed, 4-action-type audit query |
| `LogsTabComponent` | Static honest-empty — no endpoint exists |

## Extension points — what changes when a backend gap closes

- **A `'order'`/`'broker'` WebSocket broadcast**: only `OrderCenterService`'s constructor needs to change (add a `RealtimeService.on(...)` subscription, same shape as `StrategyService`'s) — the categories already exist in `RealtimeEventCategory`'s type union, nothing to add there.
- **`OrderHistoryResponse` gains the 6 missing `OrderModel` fields**: the Order Table's dimmed columns (Order Type, Filled Quantity, Strategy, Rejection Reason) flip to real with zero fetch changes — `models/order.model.ts::toOrder()` is the only place that would need new field mappings.
- **`QUEUED`/`EXPIRED` get added to `OrderStatus`**: only `utils/order-status.util.ts`'s tone map and `components/order-summary-cards/`'s two hardcoded-`unavailable` cards need updating — everywhere else already treats `OrderStatus` as the shared, authoritative union from `dashboard/models/broker.model.ts`.
- **A real Modify route ships**: the one exception in this feature that needs genuinely new UI, not just a flip — no disabled button or placeholder exists to activate, since Gap Analysis #7 deliberately built none.
- **Order-specific logs get an endpoint**: `LogsTabComponent` flips from its static empty-state to a real fetch, same "already correctly wired everywhere else" framing Risk Center used for its own Logs tab.
