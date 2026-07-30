# features/risk-center

Frontend Step 10's Risk Management Center — an operational monitoring/configuration console over the Risk Management Engine. Reuses `ApiService`/`API_PATHS` for REST, `Wallet`/`BrokerPosition` from `features/dashboard`, and `RiskEvaluation`/`RiskStatus` from `features/decision-center`. Deliberately does **not** touch `RealtimeService` — see Gap Analysis #3. Never calculates, validates, or overrides a risk decision — every number either comes straight from the backend, or is disclosed as a client-side aggregation/derivation of real inputs, never a fabricated pass/fail judgment.

## Gap Analysis (as of this step)

| # | Question | Answer |
|---|---|---|
| 1 | Existing Risk Center functionality | None — `NavigationMenuService` had a disabled `risk` placeholder, now flipped on in place. |
| 2 | Backend APIs | `GET/POST risk/config`, `GET risk/status`, `GET risk/violations`, `GET risk/limits`, `GET risk/history` (all real, working — `api/v1/routes/risk.py`). `GET broker/wallet`, `GET broker/open-positions` (real, already consumed by Dashboard). `GET audit/logs?entity_type=RiskEvent` (real, and — unlike Decision Center's Audit tab — genuinely populated). |
| 3 | WebSocket topics | None reach the browser for risk. `'risk'` **is already a valid string in `RealtimeEventCategory`'s type union** (unlike `'decision'`, which didn't exist when Decision Center was built) — but grepping every `.broadcast(` call site in the backend confirms nothing ever sends to it. The category compiling is not evidence it's live; this feature injects no `RealtimeService`, same as `DecisionService`. |
| 4 | Configuration API permissions | None beyond generic authentication — `POST /risk/config` has no role/permission gate specific to risk. Since the backend gives no safety net either (no audit, no dry-run), this feature adds its own gate at the UI layer: every save goes through a mandatory confirm dialog with a before/after diff. |
| 5 | Reusable components | `Badge`, `Card`, `Button`, `EmptyState`, `ErrorState`, `SkeletonLoader`, `PageContainer`, `StatusIndicator`, `ConfirmDialog` (used directly, not cloned — this is the first feature with a genuinely mutating, high-stakes action). `DecisionPaginationComponent` (from `decision-center`) reused directly for the Violations table — it was already 100% generic, duplicating it would have violated this step's own "never duplicate components" instruction. |
| 6 | Reusable DTOs | `RiskEvaluation`/`RawRiskDecision`/`toRiskEvaluation`/`RiskStatus` (from `decision-center/models/risk-evaluation.model.ts` — the exact same `RiskDecisionResponse` shape backs both a violation row here and a risk-correlation row there) and `Wallet`/`BrokerPosition` (from `dashboard/models/broker.model.ts`) — reused, not redefined. |
| 7 | What was missing | Everything risk-domain-specific: config/status/limits models, the exposure/margin client-derivation utilities, every component the spec's module layout calls for, and the entire confirm-gated configuration edit flow (no precedent for a mutating action existed anywhere in this codebase before this feature). |

## Known data gaps — read before trusting a number on screen

**Always unavailable, no backend source exists at all:**
- **Current Drawdown / Daily Drawdown** — `daily peak equity` is tracked internally by `risk_context_builder.py` but never returned by any response schema.
- **Active Alerts** — the sharpest gap in this feature. A real `RiskEventType` enum (`RISK_APPROVED`, `RISK_REJECTED`, `RISK_WARNING`, `RISK_LIMIT_REACHED`, `MARGIN_LOW`, `DAILY_LIMIT_REACHED`) is computed correctly and in real time by `services/risk_publisher.py` during every `POST /risk/validate` call — but only as an in-process callback (consumed by `TradingOrchestrator._on_risk_event` or a metrics counter). It is never persisted, never exposed via any GET route, never broadcast. **There is no way for the frontend to ever see a risk alert, even retroactively** — worse than Decision Center's Alerts-adjacent gaps, which at least had a bounded in-memory history to fall back on.
- **Risk config change audit trail** — `POST /risk/config` never calls the audit service. Old/new values, who changed what and why: none of it is recorded anywhere.
- **Margin Call Status / Broker Margin Status** — no such concept exists; only rule-based rejections at trade-validation time (`MarginBufferRule`, `MarginUsagePercentRule`).
- **Violation severity, resolution status, operator notes** — don't exist on the domain model. A "violation" is structurally just `RiskDecisionResponse{ allowed: false }`.
- **Risk-specific logs endpoint** — no such route exists in the backend.

**Structurally not applicable — distinct from an honest gap, since these will never populate no matter what the backend adds:**
- **Long/Short exposure breakdown** — this platform only ever buys options (`domain/entities/position.py`: "this engine only ever BUYS options... there is no short/write side"). A Long/Short split would always read 100%/0%.
- **Sector exposure** — single-underlying (NIFTY) options platform; no sector/industry classification concept exists anywhere.

The Exposure tab renders these as plain, undimmed "N/A" text — deliberately different styling from the dimmed "Not available" treatment used for genuine gaps, so an operator doesn't mistake a structural non-concept for a future backend improvement.

**Real, but client-derived — clearly labeled everywhere, never presented as a backend-computed figure:**
- **Exposure by instrument/strategy/underlying** (`utils/risk-exposure.util.ts::aggregateExposure()`) — aggregated from real, live `GET broker/open-positions` data using the exact `notional = current_price × quantity` formula `risk_context_builder.py` uses internally, plus its own `underlying = symbol.split('-')[0]` "best-effort parse" convention, carried forward verbatim. Pure arithmetic, no thresholds, no pass/fail judgment — this is presentation-layer aggregation, not a risk calculation.
- **Margin Utilization %** (`utils/risk-margin.util.ts::computeMarginUtilization()`) — `blocked_margin ÷ net_worth × 100`, the same formula `margin_rules.py` computes inline (minus its `+ cost` term, since no hypothetical trade exists client-side — this is "current" utilization, not the backend's "projected after this trade" concept).
- **Daily Risk Used %** (Overview summary card) — `(max_daily_loss − remaining_daily_loss) ÷ max_daily_loss × 100`, both inputs real.
- **Overall Risk Level** — bands the latest `risk_score` (from a small polled `/risk/history?limit=5` feed) into LOW/MODERATE/ELEVATED/CRITICAL for legibility. **Direction is inverted from the name**: per `RiskScorer`'s own docstring, a HIGH `risk_score` means comfortable headroom (safe), a LOW score means close to a configured cap (dangerous) — `utils/risk-level.util.ts` gets this right and documents it explicitly, since getting it backwards would tell an operator the exact opposite of the truth.

**Real and genuinely working — including one positive surprise versus Decision Center:**
- `/risk/violations` is real but **unbounded and never trimmed** (unlike Decision Center's capped `deque`) and takes **no `limit` param at all** — it always returns the entire list. The Violations tab shows a size-disclosure banner past `VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD` and sorts/paginates entirely client-side.
- `/risk/limits` is a **cached snapshot** from the most recent `POST /risk/validate` call, not a live figure — its `is_stale`/`snapshot_timestamp` fields are surfaced as a persistent top banner on the Limits tab, not a small badge, so a stale number can't be mistaken for current data. Before any trade has ever been validated (e.g. right after a backend restart), this endpoint returns the literal `{"limits": null}` — every summary card and tab that depends on it (Portfolio Exposure, Daily Risk Used) shows an honest "Not available," not a fabricated `0`. (This exact fabrication bug was caught live in browser testing during this feature's build and fixed before merge.)
- **Audit tab** — `GET audit/logs?entity_type=RiskEvent` is genuinely populated: `PersistenceService.record_risk_event()` writes a real row on every `POST /risk/validate` call, plus an audit-log row on every rejection. This is the **opposite** of Decision Center's Audit tab (real call, confirmed always empty) — framed positively here as the one view in this feature backed by durable storage that survives a backend restart.

## Architecture

```
RiskCenterComponent (page)
        │  reads RiskCenterService only
        ▼
RiskCenterService (route/component-scoped, like DecisionService)
  status, wallet, positions, limits, recentRiskHistory
  (polled on a timer)
  violations, auditEntries, editableConfig
  (LAZY — fetched only when their tab is first activated;
   editableConfig re-fetches on EVERY activation, deliberately
   never shared with the polled status().config, so a background
   poll can't clobber an operator's in-progress unsaved edits)
        │
        ├──▶ ApiService ──▶ GET risk/status      ┐
        ├──▶ ApiService ──▶ GET broker/wallet      ├─ polled (DEFAULT_POLL_INTERVAL_MS)
        ├──▶ ApiService ──▶ GET broker/open-positions
        ├──▶ ApiService ──▶ GET risk/limits        │
        ├──▶ ApiService ──▶ GET risk/history?limit=5 ┘
        ├──▶ ApiService ──▶ GET risk/violations   ─┐
        ├──▶ ApiService ──▶ GET audit/logs          ├─ lazy, on tab activation
        ├──▶ ApiService ──▶ GET risk/config        ─┘ (config: every activation)
        ├──▶ ApiService ──▶ POST risk/config      ─── mutating, confirm-gated
        │
        ✕  no RealtimeService.on('risk') subscription anywhere in this feature
```

## Data flow

1. `refresh()` fetches `risk/status` + `broker/wallet` + `broker/open-positions` + `risk/limits` + `risk/history` in parallel (per-section error isolation, same pattern as `DecisionService.refresh()`), on a timer — the only "live-ish" mechanism this feature has, disclosed honestly in the header rather than implying real-time updates.
2. `exposure`/`marginUtilization`/`riskLevel` are `computed()` signals derived purely from the polled data — no extra network calls.
3. Switching tabs triggers `RiskCenterComponent.selectTab()`, which calls the matching lazy `ensure*Loaded()` on first activation (`ensureViolationsLoaded()`, `ensureAuditEntriesLoaded()`) or every activation (`ensureConfigLoaded()`).
4. **Configuration edit flow**: the Configuration tab's Reactive Form is populated from `editableConfig` via an `effect()` that re-syncs on every input change (covers both the initial load and a post-save refresh). "Save Changes" computes a diff (`diffRiskConfig()`) against the last-loaded baseline and — if anything actually changed — opens `ConfirmDialogComponent` with a human-readable before/after list and an explicit "not audited, takes effect immediately" warning. Only on explicit confirmation does the component emit `confirmedSave`, which the page wires to `RiskCenterService.submitConfigUpdate()`. On success, the service updates `editableConfig` from the server's response and immediately triggers an out-of-band `refresh()` so every other tab reflects the change without waiting for the next poll tick.

## Components

| Component | Responsibility |
|---|---|
| `RiskCenterComponent` | Page composition, tab-strip ownership, orchestrating lazy tab fetches — no business logic |
| `RiskCenterHeaderComponent` | The one honest "how live is this" indicator + manual refresh + auto-poll toggle |
| `RiskSummaryCardsComponent` / `RiskSummaryCardComponent` | All 13 spec cards, always rendered — 4-state primitive (real / real-derived / unavailable / not-applicable) |
| `RiskCenterToolbarComponent` | Violations search/rule filter + CSV export — scoped to the Violations tab only |
| `RiskViolationsTableComponent` / (reused) `DecisionPaginationComponent` | Sortable, sticky-header, client-side-paginated, unbounded-result-size-disclosed table |
| `RiskDecisionBadgeComponent` / `RiskLevelBadgeComponent` / `MarketStatusBadgeComponent` | Tone-mapped badges, reused across tabs |
| `RiskCenterFooterComponent` | Last-refreshed + read-only `RiskConfig` snapshot (from the polled `status().config`) |
| `RiskViolationDetailDialogComponent` | Single violation's `rule_results` breakdown — no cross-tab correlation, unlike Decision Center's dialogs, since nothing here needs cross-engine guessing |
| `OverviewTabComponent` | Market status badge + all 13 summary cards |
| `ExposureTabComponent` | Client-derived breakdown tables + real portfolio-exposure banner + N/A blocks |
| `MarginTabComponent` | Real wallet fields + derived utilization bar + honest Margin Call Status note |
| `LimitsTabComponent` | Full `RiskLimitsResponse` dump with a persistent staleness banner |
| `ViolationsTabComponent` | Composes the toolbar + table, wires row-click to the detail dialog |
| `AlertsTabComponent` | 100% static honest-empty — no API call attempted |
| `ConfigurationTabComponent` | Reactive Form + diff computation + confirm-gate — never calls the service directly |
| `AuditTabComponent` | Real, positively-framed, genuinely-populated audit query |
| `LogsTabComponent` | Static honest-empty — no endpoint exists |

## Extension points — what changes when a backend gap closes

- **A `'risk'` WebSocket broadcast**: only `RiskCenterService`'s constructor needs to change (add a `RealtimeService.on('risk')` subscription, same shape as `StrategyService`'s) — the category already exists in `RealtimeEventCategory`'s type union, nothing to add there.
- **Risk alerts get persisted/exposed**: only `AlertsTabComponent` and `risk-alert.model.ts`'s currently-dead `RiskAlert`/`RiskAlertType` types need to be wired up to a real fetch — no other component touches them.
- **Config-change auditing gets added**: nothing in this frontend needs to change at all — `AuditTabComponent` already renders real rows the moment `GET audit/logs?entity_type=RiskEvent` starts returning config-change entries, same "already correctly wired" framing Decision Center used for its own Audit tab.
- **`/risk/violations` gets a `limit`/offset param**: only the lazy fetch call in `RiskCenterService.reloadViolations()` and the size-warning threshold logic in `RiskViolationsTableComponent` need to change.
- **Drawdown fields get added to a response schema**: only the two "Current/Daily Drawdown" summary cards flip from `unavailable` to `real` — no new fetch, since they'd piggyback on an existing polled endpoint (`risk/limits` or `risk/status`).
- **Risk config editing gets role-gated on the backend**: this frontend's confirm-dialog gate is a UI-layer safety net, not an authorization boundary — a real 403 from the backend would surface through `RiskCenterService.submitConfigUpdate()`'s existing error handling with no code changes needed.
