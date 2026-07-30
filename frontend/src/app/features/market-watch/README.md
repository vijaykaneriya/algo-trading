# features/market-watch

Frontend Step 6's Market Watch — the primary source of instrument/quote data for every future trading module. Reuses `RealtimeService` (Step 5) for live updates and `ApiService`/`API_PATHS` for REST — no new WebSocket plumbing, no duplicated auth/HTTP layers.

## Gap Analysis (as of this step)

| # | Question | Answer |
|---|---|---|
| 1 | Existing Market Watch functionality | None — clean slate. `NavigationMenuService` had a disabled placeholder at `/market/watch`, now flipped on. |
| 2 | Backend APIs | `GET instrument/watchlist` (option-chain instrument list + `last_price`), `GET scanner/candidates` (volume/OI/bid/ask for the subset that passed scanning), `GET context/session` (session/trading-window, already used by Dashboard). No search endpoint anywhere. |
| 3 | WebSocket topics | None reach the browser — re-verified against backend source, same finding as Frontend Step 5. |
| 4 | Reusable components | `Badge`, `Card`, `Button`, `StatusIndicator`, `EmptyState`, `ErrorState`, `LoadingSpinner`, `SkeletonLoader`, `PageContainer`, `PageHeader`, `ConnectionStatusIndicator` — all reused as-is. No table/search-bar/dropdown existed — built feature-scoped here. |
| 5 | Reusable services | `RealtimeService`, `ApiService`, `AuthService`/`authGuard`, `StorageService`, `LoggerService`, `NotificationService`. |
| 6 | What was reused | All of the above, plus Dashboard's route-scoped-service + parallel-fetch-with-per-section-error-isolation pattern, and its `TradingSessionInfo`/`MarketSession` model directly (`@features/dashboard/models/market-status.model`) rather than redefining it. |
| 7 | What was missing | Everything domain-specific: instrument/watchlist/quote models, the fetch+merge service, watchlist CRUD, search/filter, every component listed in the spec. |

## Known data gaps — read before trusting a number on screen

The backend has **no general instrument master** — `GET instrument/watchlist` is scoped to one configured underlying's option chain (NIFTY options as of this step), not a broad equity/index universe. Neither it nor `scanner/candidates` provides OHLC, previous close, 52-week high/low, or change/change%. **`Instrument`'s corresponding fields (`open`, `high`, `low`, `close`, `previousClose`, `change`, `changePercent`, `fiftyTwoWeekHigh`, `fiftyTwoWeekLow`) are always `null` today** — rendered as "—" via `CurrencyCompactPipe`/`PercentageFormatPipe`'s own null handling, never fabricated. This is the same "honest architecture over fake data" choice this project made for `AuthService` before real auth existed and `RealtimeService` against a nonexistent WS endpoint. The moment a real instrument-master/quote endpoint exists, `MarketWatchService.fetchInstruments()`/`toInstrument()` are the only places that need to change.

## Architecture

```
MarketWatchComponent (page)
        │  reads MarketWatchService + WatchlistService only
        ▼
MarketWatchService            WatchlistService
  (route/component-scoped,      (root-provided — survives
   like DashboardService)        navigating away and back)
  instruments, session,         watchlists, favorites,
  loading, failedSections       recentlyViewed, recentSearches,
        │                       selectedKey
        ├──▶ ApiService ──▶ GET instrument/watchlist
        ├──▶ ApiService ──▶ GET scanner/candidates (enrichment)
        ├──▶ ApiService ──▶ GET context/session
        └──▶ RealtimeService.subscribe('market') / .on('market')
                    (wired, receives nothing yet — see Known data gaps)
```

`MarketWatchService` is provided in `MarketWatchComponent`'s own `providers: [...]` (not `providedIn: 'root'`), exactly like `DashboardService` — its auto-refresh timer starts when the route activates and stops via `ngOnDestroy` when the operator navigates away. `WatchlistService` is `providedIn: 'root'` deliberately — a favorite or watchlist should still be there next time Market Watch opens, and there's no backend to round-trip to for that state anyway.

## Data flow: REST snapshot + realtime overlay

1. `refresh()` fetches `instrument/watchlist` (primary, full universe) and `scanner/candidates` (enrichment, merged by `security_id`) in parallel, plus `context/session`. Each is isolated via `fetchSection`-style error handling — a failing candidates request never blanks the instrument list, matching `DashboardService`'s established pattern.
2. Every instrument is keyed by `securityId` (== `Instrument.key`) — the backend's own "authoritative identity" convention (see `InstrumentMetadata`'s docstring on the backend).
3. `RealtimeService.subscribe('market')` is called once per refresh cycle; `RealtimeService.on('market')` merges any future tick (parsed via `isMarketTickPayload`/`toMarketTick`) into the matching instrument by `securityId`. Since no backend feed exists yet, this path is exercised by tests (`FakeWebSocket`) but never fires in production today — it's the one thing that starts working automatically the moment a real feed exists, no `MarketWatchComponent`/template changes required.
4. A fixed-interval REST poll (`autoRefreshEnabled`/`refreshIntervalMs`, default 15s) is the actually-working "live-ish" mechanism today.

## Watchlist model

Client-side only (`WatchlistService`, `StorageService`-persisted) — no backend watchlist-persistence endpoint exists. One non-deletable `Default Watchlist` always exists; the operator can create/rename/delete/pin any number of custom ones. **The default view is "All Instruments"** (`activeWatchlistId() === null` in `MarketWatchComponent`), not the (initially empty) default watchlist — picking a specific watchlist narrows the center table to just its `instrumentKeys`. Favorites and Recently-Viewed are separate, simpler concepts (a `Set<string>` and a bounded most-recent-first array respectively) — not watchlists themselves. "Future cloud synchronization" (spec) is the deliberate extension point: every mutating `WatchlistService` method funnels through its own `persist()`-style calls; swapping in a backend-backed implementation later changes only this service, never a component.

## Search

No backend search endpoint exists (confirmed — see Gap Analysis). `SearchBarComponent` filters client-side over the already-loaded `instruments` list: a debounced (250ms, genuine RxJS `Subject` — matches the Real-Time Foundation's own "signals for state, RxJS for streams" convention) symbol-substring match, plus immediate Exchange/Instrument-Type dropdown filters and autocomplete suggestions. `MarketWatchComponent` combines the emitted `MarketWatchSearchFilters` with the active watchlist selection in one `computed()` (`filteredInstruments`). Recent searches persist via `WatchlistService.recordSearch()`.

## Market status mapping

`MarketStatusBadgeComponent` maps the backend's 7-state `MarketSession` (`GET context/session`, wall-clock-derived) down to the spec's own vocabulary (Open/Closed/Pre-Open/Post-Market/Holiday/Unknown) via `market-watch-tone.util.ts::marketWatchStatus()`. **"Holiday" is never produced** — no holiday calendar exists on the backend; a null/unrecognized session maps to "Unknown," not a guessed holiday.

## Components

| Component | Responsibility |
|---|---|
| `MarketWatchComponent` | Page composition + derived state only — no fetching, no business logic |
| `WatchlistPanelComponent` | Left panel: All Instruments / watchlists (create/rename/delete/pin) / favorites / recently-viewed |
| `SearchBarComponent` | Debounced search + exchange/type filters + autocomplete + recent searches |
| `InstrumentTableComponent` | Sortable, sticky-header, empty/loading/error-state table |
| `InstrumentDetailComponent` | Right panel: quote summary, OHLC/volume, market-depth + chart placeholders, instrument info, add/remove-watchlist |
| `QuoteCardComponent` | The LTP/change/OHLC/volume block reused inside the detail panel |
| `PriceChangeBadgeComponent` | Tone-mapped change/%change badge, reused in the table and the detail panel |
| `FavoriteButtonComponent` | Star toggle, reused in the table row and the detail panel header |
| `MarketStatusBadgeComponent` | Session → spec vocabulary badge |
| `ConnectionStatusIndicatorComponent` | Reused as-is from `shared/components` (Frontend Step 5) — not rebuilt |

## Extension points — how future modules consume this

- **Scanner** (Frontend Step 7): reads instrument identity/quote data the same way this module does — via `MarketWatchService`-equivalent REST calls to `scanner/candidates` and `RealtimeService.on('market')` — and can deep-link into Market Watch by instrument key (`securityId`) for "View in Market Watch" style actions. Nothing in Scanner should re-fetch or re-model an instrument Market Watch already has.
- **Strategy / Decision Engine**: consumes `RealtimeService.on('market')`/`.on('strategy')` directly for live context; if it needs "which instruments is the operator watching," it reads `WatchlistService.watchlists()`/`.favoriteKeys()` rather than duplicating watchlist storage.
- **Order Management / Trade Management**: when placing an order against a specific instrument, reads `Instrument` (by `securityId`) from `MarketWatchService.instruments()` for symbol/lot-size/tick-size metadata rather than re-fetching it — `MarketWatchService` is the one place this data lives once loaded.
- **A future instrument master / real search endpoint**: only `MarketWatchService.fetchInstruments()` and `Instrument`'s mapper (`toInstrument`) change; every component and the `Instrument` shape itself stay the same.
- **A future live feed**: only `EventRouter`'s parse logic (Step 5) and `market-tick.model.ts`'s assumed shape need adjusting — `MarketWatchService`'s `RealtimeService.on('market')` subscription is already correctly wired and merges by `securityId` today.
