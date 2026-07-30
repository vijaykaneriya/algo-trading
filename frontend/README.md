# Algo Trading Platform — Frontend

Angular 20 (standalone components, signals) foundation for the algorithmic trading platform's frontend. This is **infrastructure only** — no trading screens exist yet. It exists so every future feature module (Dashboard, Market, Strategies, Risk, Trading, Reports, ...) has a consistent shell, styling system, HTTP layer, and set of reusable pieces to build on, instead of each one reinventing them.

The backend is a separate FastAPI service (`../backend`) — see its own README for the API this app will eventually call.

## Getting started

```bash
npm install
npm start          # ng serve — http://localhost:4200
npm run build       # production build -> dist/
npm test            # Karma + Jasmine, headless Chrome
npm run lint         # ESLint (angular-eslint + typescript-eslint)
npm run format        # Prettier, writes changes
npm run format:check   # Prettier, check only (CI-friendly)
```

## Folder structure

```
src/
  app/
    core/              # Singleton, app-wide concerns. Everything here is providedIn: 'root'.
      api/             # ApiService — the one HTTP entry point feature code should use
      auth/            # Authentication/authorization foundation — see its own README
      config/          # GlobalErrorHandler and other app-wide configuration classes
      constants/       # Routes, API paths, storage keys, app/theme/layout/auth constants
      guards/          # authGuard, guestGuard, roleGuard, permissionGuard
      interceptors/    # HttpInterceptorFn functions, composed in app.config.ts
      models/          # Shared base types: ApiResponse, ApiError, Pagination, NavItem, AuthUser, ...
      services/        # Config, logging, storage, theme, notifications, navigation, ...
      testing/         # Shared TestBed helpers (e.g. provideTestAppEnvironment())
      tokens/          # InjectionTokens (WINDOW, APP_ENVIRONMENT)
    features/          # Feature modules, one folder per feature: auth/login, dashboard, ...
    layout/            # The app shell — rendered once, wraps every authenticated route
      shell/           # Composes header + sidebar + content + footer + toast host
      header/ sidebar/ footer/ breadcrumb/   # Shell regions
      not-found/ forbidden/                  # 404 + 403 catch-alls, see below
    shared/            # Reusable, generic, presentation-only building blocks
      components/      # Button, Card, PageHeader, EmptyState, Badge, UserMenu, ... (no business logic)
      directives/      # auto-focus, click-outside
      pipes/           # currency-compact, humanize-enum, percentage-format, truncate
      utilities/       # Pure functions: date/number/currency/percentage/string/object/array/validation/jwt
      validators/      # Reactive Forms validators (positive-number, range)
    app.config.ts      # DI providers: router, HttpClient + interceptor chain, error handler, session-restore initializer
    app.routes.ts       # Top-level routing — see Routing below
  environments/         # environment.ts (dev) / environment.production.ts, swapped at build time
  styles/               # Global SCSS — see Bootstrap & SCSS below
```

**Where does a new file go?** If it's a singleton service/model/constant every feature might need → `core/`. If it's a reusable, presentation-only component/pipe/directive/util with zero business meaning → `shared/`. If it's specific to one feature (orders, risk, ...) → a new folder under `features/` in a later step, never `core/` or `shared/`.

## Architecture decisions

- **Standalone components everywhere, no NgModules.** Every component declares its own `imports: [...]`. Lazy loading is per-route (`loadComponent`/`loadChildren`), not per-module.
- **Signals for state, not Subjects/BehaviorSubjects.** Every stateful service (`ThemeService`, `LoadingService`, `SidebarStateService`, `NotificationService`, ...) exposes a `signal`/`computed`, read via `.asReadonly()` where external mutation shouldn't be possible. RxJS is still used for genuinely async streams (HTTP, router events) — `toSignal()` bridges the two where a component wants the signal API.
- **The event/state seam is DI, not `@Input`.** `SidebarComponent`, `HeaderComponent`'s toggle buttons, etc. read their state directly from an injected service (`SidebarStateService`, `ThemeService`) rather than receiving it via `@Input`/emitting via `@Output`. This is what lets a header button and a keyboard shortcut and a future settings page all control the same state without wiring a chain of inputs/outputs through every component in between.
- **`core/` singletons are pure composition, never instantiate their own dependencies.** Every `core/services/*.ts` file only calls `inject()` on other core services/tokens — no `new SomeService()`, no reaching into `environment` directly (that's `ConfigurationService`'s one job, via the `APP_ENVIRONMENT` token so tests can substitute it).
- **HTTP is layered, not ad hoc.** Feature code calls `ApiService.get/post/put/patch/delete(path)` with a path *relative* to the API base — never `HttpClient` directly, never a full URL. `base-url`, `correlation-id`, `logging`, `error`, `loading`, `timeout` interceptors handle the rest centrally (see `app.config.ts` for the composition order, which is load-bearing — see the comment there on why `errorInterceptor` must sit before `timeoutInterceptor`, not after).
- **Global error handling is layered too, deliberately not deduplicated into one function:** `error.interceptor.ts` normalizes HTTP failures into `ApiError` and toasts non-4xx ones; `GlobalErrorHandler` is Angular's framework-level catch-all for everything else (template/event-handler exceptions); neither re-handles what the other already did. No user ever sees a raw stack trace from either.
- **Placeholder ≠ non-functional.** Where the spec calls for a "placeholder" (confirm dialog, sidebar nav items, `refresh-token.interceptor.ts`), the placeholder is fully working *code* with an intentionally inert *effect* — e.g. the sidebar's nav items are real `NavItem`s with real icons/labels, marked `disabled: true` so they render but don't navigate (no route exists for them yet). This means turning a placeholder "on" later is a one-line change, not a rewrite. (`authGuard` was this kind of placeholder through Step 2; Frontend Step 3 gave it a real `AuthService` to check — see below.)
- **Reused vs. new component instance.** `theme-toggle`, `sidebar-toggle`, `version-badge`, `environment-badge` are their own tiny components (not just markup inside `HeaderComponent`) specifically so a future settings page or footer redesign can drop them in elsewhere without duplicating the theme/sidebar-toggling logic.

## Routing

`app.routes.ts` has two top-level branches: a guest-only `/login` (no shell chrome) and `ShellComponent` (gated by `authGuard`) with everything else as its children — this means every route under the shell gets both the header/sidebar/footer/toast-host AND authentication protection for free, and a future feature route only needs to add itself to the `children` array.

- `/login` → `LoginComponent`, guarded by `guestGuard` (redirects an already-authenticated user to `/`).
- `''` → redirects to `/dashboard` (a plain `redirectTo`, not a component — the sidebar's Dashboard link would otherwise show as "active" on every route if `/` itself were the dashboard, since `routerLinkActive` there uses `exact: false`).
- `/dashboard` → `DashboardComponent` (Frontend Step 4) — the operational command-center every session lands on; see `features/dashboard/README.md` for its own architecture.
- `403` → `ForbiddenComponent`, `404` → `NotFoundComponent`, and `**` redirects to `404`.
- See `core/auth/README.md` for the full authentication/authorization architecture — token flow, guards, permission model, session management.

## Bootstrap & SCSS

Bootstrap 5.3 + Bootstrap Icons, **never edited in `node_modules`**. All customization happens in `src/styles/`:

```
styles/
  themes/_variables.scss   # Bootstrap $variable overrides — MUST load before "bootstrap/scss/bootstrap"
  themes/_dark.scss        # This app's own (non-Bootstrap) CSS custom properties for light/dark
  base/_reset.scss         # The handful of element defaults Bootstrap's reboot doesn't cover
  base/_typography.scss
  layout/_shell.scss       # The app shell's structural grid (.app-shell, .app-shell__header, ...)
  components/_overrides.scss  # Small, scoped tweaks to Bootstrap's own component styles
  utilities/_spacing.scss, _mixins.scss, _functions.scss, _responsive.scss
```

`src/styles.scss` is the single entry point and its import order is load-bearing: variable overrides → Bootstrap itself → base → layout → components → utilities → themes (dark-mode last, so its overrides win). Don't add a new `@import` anywhere else.

**Dark mode** uses Bootstrap 5.3's native `data-bs-theme` attribute (`$enable-dark-mode: true` in `_variables.scss`) — `ThemeService` is the only thing that sets this attribute, via an `effect()`. Most component colors re-theme automatically through Bootstrap's own dark-mode CSS; the handful of custom surfaces this app introduces (`--app-shell-bg`, `--app-surface-bg`, `--app-border-color`) are defined for both `[data-bs-theme='light']` and `[data-bs-theme='dark']` in `_dark.scss`.

**Layout components' host elements** (`HeaderComponent`, `SidebarComponent`, `FooterComponent`) set `:host { display: contents; }` — without it, the custom element (`<app-header>` etc., `display: inline` by default) breaks `.app-shell`'s flexbox layout, since the flex item needs to be the component's *inner* templated element, not the host wrapper.

## Application layout (Frontend Step 2)

Everything in this section is **layout infrastructure only** — reused by every future feature module, containing zero trading/business logic itself.

### Layout architecture

```
ShellComponent (routed as app.routes.ts's one top-level component)
├── HeaderComponent            — top bar: sidebar toggle, app name, clock, notifications/user-menu
│                                 placeholders, ThemeToggle, EnvironmentBadge, VersionBadge
├── .app-shell__body (flex row)
│   ├── SidebarComponent       — nav tree + pin button (desktop) / off-canvas drawer (mobile)
│   ├── [backdrop button]      — mobile-only, mounted by ShellComponent when sidebar.isMobile() && mobileOpen()
│   └── main.app-shell__content
│       ├── BreadcrumbComponent — derived from ActivatedRoute.data, one <nav> per route
│       └── router-outlet       — every feature route renders here, inside .app-shell__container
├── FooterComponent            — copyright, connection-status placeholder, build/version info
└── ToastHostComponent         — single global mount point for NotificationService's queue
```

`ShellComponent` owns no layout state itself — it only reads `SidebarStateService` to decide whether to render the mobile backdrop. Every other region reads its own state directly from the service that owns it (see "DI, not `@Input`" above).

### Component responsibilities

| Component | Owns | Does not own |
|---|---|---|
| `ShellComponent` | Composing the regions + `router-outlet`; mobile backdrop visibility | Sidebar/theme state itself |
| `HeaderComponent` | Live clock; composing `SidebarToggle`/`ThemeToggle`/badges | Sidebar expand/collapse logic (delegates to `SidebarToggleComponent` → `SidebarStateService`) |
| `SidebarComponent` | Rendering `NavigationMenuComponent`; pin button (desktop only); focusing the nav on mobile open | The expanded/collapsed/pinned/mobileOpen booleans (all in `SidebarStateService`) |
| `NavigationMenuComponent` | Recursive nav-tree rendering; per-group expand/collapse; disabled vs. real `routerLink` items | Knowing what the menu *contains* (that's `NavigationMenuService`) |
| `BreadcrumbComponent` | Rendering `BreadcrumbService.segments()` as a `<nav>` trail, or nothing for a single/zero-segment trail | Deriving the trail (that's `BreadcrumbService`) |
| `FooterComponent` | Static app/version/connection info | Any real backend connection state (placeholder until a feature module needs one) |
| `PageContainerComponent` | The fluid/fixed container, optional title/subtitle/actions row, toolbar slot, loading-vs-content swap | Business content (feature pages project their own content in) |

### Responsive strategy

Breakpoints (`core/constants/layout.constants.ts#LAYOUT_BREAKPOINTS`) mirror Bootstrap 5.3's grid exactly (`sm 576 / md 768 / lg 992 / xl 1200 / xxl 1400`), so JS-side layout decisions (`WindowService.resolveLayoutMode()`) and CSS-side ones (Bootstrap's own `d-*` utilities) never disagree about where a breakpoint falls.

- **`< md` (mobile)**: `WindowService.isMobile()` is `true`. The sidebar becomes an off-canvas drawer (`width: 0` via `.is-mobile-hidden` until opened), toggled by the same hamburger button that collapses it on desktop — `SidebarStateService.toggleExpanded()` branches on `isMobile()` internally so callers don't have to. Opening it focuses the nav (`SidebarComponent`'s constructor `effect()`) and mounts a full-screen backdrop button that closes it on click.
- **`≥ md` (tablet/laptop/desktop)**: the sidebar is a persistent, pushed flex child that only toggles between `--app-sidebar-width-expanded` (260px) and `--app-sidebar-width-collapsed` (72px) — it never overlays content at these widths.
- **Fixed-height chrome, adaptive content**: `--app-header-height` (56px) and `--app-footer-height` (40px) are constant across all breakpoints (`SidebarComponent`'s mobile-overlay positioning reads the header height directly, so it can't vary). Content that would otherwise wrap and overflow a fixed-height region — `FooterComponent`'s copyright/build/version text — is instead progressively hidden with `d-none d-sm-inline`/`d-md-inline`/`d-lg-inline` utilities, so the footer always renders on one line and never grows past its 40px budget. Prefer this pattern (hide-by-breakpoint) over `flex-wrap` for anything living inside fixed-height chrome.

### Navigation system

`NavigationMenuService` exposes the sidebar's tree as a `signal<NavItem[]>` (`menu`). A future feature module calls `registerMany([...])` to add its own entries — `NavigationMenuComponent` itself never changes. Today's tree (`core/services/navigation-menu.service.ts`) is entirely `disabled: true` placeholders: real `icon`/`label`/`route` shape, but `NavigationMenuComponent` renders a disabled leaf as an inert `<span aria-disabled="true">`, never an `<a routerLink>`, so nothing links to a route that doesn't exist yet. Flipping a feature "on" later is a one-line `disabled: false` (plus a real route), not a rewrite. Groups (items with `children`) render as a `<button>` that toggles a nested `<app-navigation-menu>`, collapsed by default, with `aria-expanded` kept in sync.

### Theme system

`ThemeService` holds a single `mode` signal (`'light' | 'dark' | 'auto'`, default `'auto'`), persisted to `localStorage['atp.theme']`. `ThemeToggleComponent` cycles `light → dark → auto → light`. `resolvedTheme` is a `computed()` that resolves `'auto'` against `matchMedia('(prefers-color-scheme: dark)')` (live — a `change` listener re-applies the theme if the OS preference flips while `mode === 'auto'`). An `effect()` in the constructor is the *only* place that writes Bootstrap's `data-bs-theme` attribute; everything else re-themes automatically through Bootstrap 5.3's own dark-mode CSS plus this app's `--app-shell-bg`/`--app-surface-bg`/`--app-border-color` custom properties (`styles/themes/_dark.scss`). A `prefers-reduced-motion: no-preference`-guarded rule in `base/_reset.scss` animates `background-color`/`color`/`border-color` on theme change for `body`, `.card`, and the three shell regions — scoped, not a global `*` transition, so it can't mask other layout transitions.

### SCSS structure

Layout-specific SCSS lives beside its component (`layout/shell/shell.component.scss`, `layout/sidebar/sidebar.component.scss`, ...) for anything scoped to that component's own template, and in `styles/layout/_shell.scss` for the shared structural grid (`.app-shell`, `.app-shell__header`, `.app-shell__sidebar`, `.app-shell__content`, `.app-shell__footer`, `.app-shell__backdrop`) — see "Bootstrap & SCSS" above for the full global structure and import order. The header/footer/sidebar-height/sidebar-width pixel values exist in *two* places on purpose: as CSS custom properties in `_shell.scss` (`--app-header-height` etc., since component-level `.scss` files compile separately and need the value at runtime — e.g. the sidebar's mobile-overlay `top` offset) and as `LAYOUT_CONSTANTS` in `layout.constants.ts` (for anything JS-side). They're kept in sync by hand; there's no build-time link, so a change to one must be mirrored in the other.

### Animations

`@angular/animations` (via `provideAnimationsAsync()` in `app.config.ts`) is used exactly once, deliberately — `ToastHostComponent`'s enter/leave `trigger`. Everything else (sidebar width, theme colors) uses plain CSS `transition`, which is enough for a single interpolated property and avoids pulling the animations runtime into a code path that doesn't need it.

### Future extension points

A new feature module (Dashboard, Market, Strategies, Risk, Trading, Reports, ...) needs to touch exactly three things, none of which are in this list:

1. **`app.routes.ts`** — add a `children` entry under `ShellComponent`'s existing route (`loadComponent`/`loadChildren`), with `data: { breadcrumb: 'Dashboard', breadcrumbIcon: 'bi-speedometer2' }` if it wants a breadcrumb trail. `BreadcrumbComponent` and `PageContainerComponent` need no code changes to pick it up.
2. **`NavigationMenuService.registerMany([...])`** (or flip an existing placeholder's `disabled: false` once its route exists) — the sidebar renders it with zero `NavigationMenuComponent` changes.
3. **Its own page component**, composing `PageContainerComponent` (`title`/`subtitle`/`[page-header-actions]`/`[page-toolbar]`/`loading`) for the standard page chrome, and whatever `shared/components` pieces it needs (`Card`, `Button`, `EmptyState`, ...) — it renders inside `<router-outlet>` and never touches `ShellComponent`, `HeaderComponent`, or `SidebarComponent` directly.

## Authentication & authorization (Frontend Step 3)

Full architecture, token flow, permission model, and session-management details live in **`src/app/core/auth/README.md`** — this section is the short version plus what it means for everything else in this README.

- **`AuthService`** (`core/auth/auth.service.ts`) is the one façade the presentation layer talks to — `login()`, `logout()`, `restoreSession()`, plus re-exported `isAuthenticated`/`currentUser`/`sessionStatus`/`loading` signals. It orchestrates `TokenService` (the only thing that touches token storage), `UserContextService` (current user + roles/permissions), `SessionService` (session lifecycle status), and `AuthorizationService` (role/permission checks) — none of which a component should inject directly.
- **`LoginComponent`** (`features/auth/login/`) is the first thing under `features/` — a guest-only route (`guestGuard`) rendered *outside* `ShellComponent` (no header/sidebar chrome makes sense for a user who isn't in yet). Username/email + password + show/hide + remember-me + inline validation + a friendly inline error on failure (never a raw stack trace).
- **Guards**: `authGuard` (real now, not the Step 1/2 permissive placeholder) protects `ShellComponent`'s whole route tree in one place; `guestGuard` is its inverse for `/login`; `roleGuard(...roles)`/`permissionGuard(...perms)` are factories a feature route opts into for finer-grained access.
- **`UserMenuComponent`** replaces the header's Step 2 disabled "User menu" placeholder — shows the authenticated user's name and a working "Log out".
- **Interceptor chain gained one member**: `authTokenInterceptor` (attaches `Authorization: Bearer <token>`), positioned right after `correlationIdInterceptor` in `app.config.ts` — it only sets a header, so (unlike `errorInterceptor`/`timeoutInterceptor`) its position doesn't affect catch visibility. `errorInterceptor` gained centralized 401 (→ `AuthService.logout()`) and 403 (→ toast) handling.
- **Bootstrapping gained a step**: `provideAppInitializer()` in `app.config.ts` resolves `AuthService.restoreSession()` before the router's first navigation, so a guard never runs while a persisted session is still being validated.
- **Backend now real (Backend Step 15)**: `AuthService.login()`'s `POST auth/login`, `GET auth/me`, and `POST auth/logout` all hit a genuinely working backend (JWT + bcrypt, `backend/src/services/auth_service.py`) — this was a known gap when Frontend Step 3 shipped (the backend had no user-auth endpoints yet) and was closed immediately after. There's no registration endpoint by design — see `backend/scripts/create_user.py` for how a user account actually gets created.

## Dashboard (Frontend Step 4)

Full architecture (refresh strategy, state management, API integration, extension points) lives in **`src/app/features/dashboard/README.md`** — this section is the short version.

- **`DashboardComponent`** (`/dashboard`, the route `''` redirects to) is the operational command-center every session lands on after login — an operational *monitoring* dashboard, not a chart-heavy analytics page. It composes reusable card/section components and reads a route-scoped `DashboardService` for all data; it does no fetching itself.
- **`DashboardService`** is deliberately **not** `providedIn: 'root'` — it's provided in `DashboardComponent`'s own `providers: [...]` so its auto-refresh `setInterval` starts when the route activates and is torn down (via `ngOnDestroy`) when the user navigates away, rather than polling forever in the background.
- **12 GET endpoints, fetched in parallel, each failing independently** — one endpoint erroring (e.g. the market feed being down) degrades only that card/table to an error state with retry, never blanks the whole page. See that service's own docstring on `fetchSection()`.
- **Two real Quick Actions**: `POST orchestrator/pause`/`resume` are genuinely wired (not placeholders) — only "Emergency Stop" and "View Logs" stay permanently disabled, matching the spec's own scope (Emergency Stop is explicitly a placeholder; there's no Logs page to link to yet).
- **Charts are minimal, by design**: three ECharts widgets (P&L trend, trade distribution, order status), lazy-loaded through one shared `EChartComponent` wrapper — the only place `echarts` is imported anywhere in this app.
- **`FoundationHomeComponent` is gone** — Step 1 built it as an explicitly temporary placeholder ("meant to be deleted, not extended, once a real dashboard route exists"); this step is that moment.

## Real-time communication (Frontend Step 5)

Full architecture (connection lifecycle, subscription model, event routing, extension points) lives in **`src/app/core/realtime/README.md`** — this section is the short version.

- **`RealtimeService`** (`core/realtime/realtime.service.ts`) is the one façade — "future modules must never open their own WebSocket connections." It orchestrates `ConnectionManager` (socket lifecycle, reconnect backoff, heartbeat), `SubscriptionManager` (reference-counted topic/channel tracking, auto-resubscribe after reconnect), and `EventRouter` (parses and routes inbound messages by category), none of which a component should inject directly.
- **Connects/disconnects itself**, tied to `AuthService.isAuthenticated()` — logging in opens the one shared connection, logging out closes it. This only actually happens once something injects `RealtimeService` (Angular root services are lazy) — `ConnectionStatusIndicatorComponent`, mounted in `HeaderComponent`, is that trigger.
- **Two-stage `recovering → connected` state**: the socket is technically open the instant it connects, but state stays `'recovering'` until every active subscription has been resent — making "resubscribe after reconnect" automatic and giving `isConnected()` a real distinction between "socket open" and "fully operational."
- **Heartbeat format-agnostic by design**: the real backend's heartbeat reply shape isn't known yet, so liveness is "any message arrived recently," not "a specific pong was received" — this stays correct regardless of what the backend eventually sends.
- **No backend WebSocket endpoint exists yet** (verified against backend source, not assumed) — `connect()` is genuinely wired and will genuinely attempt a connection, fail, and retry with backoff against today's backend, the same "real code, honestly failing against a not-yet-built endpoint" pattern used for `AuthService.login()` before Backend Step 15. Live-verified: the header's connection indicator cycles through `connecting`/`reconnecting` with backoff and the app stays fully interactive — no crash.
- **Three infrastructure components only** (`ConnectionStatusIndicatorComponent`, `ReconnectButtonComponent`, `RealtimeHealthBadgeComponent`) — no Market/Scanner/Trades/Orders/Portfolio business UI ships in this step; that's for a future feature module to build on top of `RealtimeService.subscribe()`/`.on(category)`.

## Market Watch (Frontend Step 6)

Full architecture (data flow, watchlist model, search, market status mapping, known data gaps, extension points) lives in **`src/app/features/market-watch/README.md`** — this section is the short version.

- **`MarketWatchComponent`** (`/market/watch`, the nav sidebar's previously-disabled "Market Watch" entry, now live) is the primary source of instrument/quote data for every future trading module (Scanner, Strategy, Order Management, ...). Three-panel layout: watchlists/favorites/recently-viewed on the left, a sortable instrument table in the center, selected-instrument detail on the right.
- **`MarketWatchService`** (route-scoped, like `DashboardService`) fetches `instrument/watchlist` (primary instrument universe) and `scanner/candidates` (volume/OI/bid/ask enrichment, merged by `security_id`) in parallel, polls on a timer, and subscribes to `RealtimeService.on('market')` for live ticks — wired and tested, but nothing arrives yet since no backend WebSocket feed exists (same finding as Frontend Step 5).
- **No fabricated data.** Neither backend endpoint provides OHLC, previous close, 52-week high/low, or change% — those fields stay `null` on every `Instrument` and render as "—", never a guessed value. The backend's Instrument Selection Engine is also scoped to one underlying's option chain (NIFTY options), not a general equity/index catalogue — see the feature README's "Known data gaps" for the full picture.
- **`WatchlistService`** (`providedIn: 'root'`, unlike `MarketWatchService`) owns watchlists/favorites/recently-viewed/recent-searches, `StorageService`-persisted — no backend watchlist-persistence endpoint exists, so this is client-side only today, with cloud sync as a documented future extension point.
- **Search is client-side** (no backend search endpoint exists) — a debounced symbol-substring filter plus exchange/instrument-type dropdowns, computed over the already-loaded instrument list.
- **No trading logic anywhere** — this module only displays and organizes data the backend already computed.

## Coding standards & naming conventions

- **Strict TypeScript, no `any`.** `strict: true` plus `noImplicitOverride`/`noPropertyAccessFromIndexSignature`/`noImplicitReturns`/`noFallthroughCasesInSwitch` in `tsconfig.json`; `@typescript-eslint/no-explicit-any` is an error, not a warning.
- **`import type` for type-only imports** (`@typescript-eslint/consistent-type-imports`, enforced) — keeps the compiled bundle from pulling in something that's erased at runtime anyway.
- **`OnPush` change detection on every component.** Combined with signals, this means a component only re-renders when a signal it reads actually changes — no manual `markForCheck()` needed in the common case.
- **File naming**: `kebab-case.type.ts` — `theme.service.ts`, `button.component.ts`, `api-error.model.ts`, `positive-number.validator.ts`, `truncate.pipe.ts`, `auto-focus.directive.ts`, `theme.constants.ts`, `app-config.token.ts`. One class/const per file, filename matches the exported symbol.
- **Selectors**: components `app-kebab-case` (element selector), directives `appCamelCase` (attribute selector) — enforced by `eslint.config.js`'s `@angular-eslint/component-selector`/`directive-selector` rules.
- **Boolean `input()`s use `{ transform: booleanAttribute }`** (e.g. `readonly pill = input(false, { transform: booleanAttribute })`), so a template can write the ergonomic bare attribute (`<app-badge pill>`) instead of always needing `[pill]="true"` — without the transform, Angular's strict template checker rejects the bare form (empty string isn't assignable to `boolean`).
- **No dead code, no duplicate logic.** If a piece of markup/CSS/logic starts showing up in three components, it becomes a fourth, shared one instead — e.g. why `theme-toggle`/`sidebar-toggle` exist as their own components rather than being copy-pasted into every place a toggle button appears.

## Component guidelines (`shared/components`)

- **Pure presentation.** Nothing under `shared/` imports from a future `features/*` module or knows what an "order" or a "position" is. If a component needs domain data, the caller passes it in — the component itself stays generic (`StatusIndicator`'s `tone` is `'success' | 'warning' | 'danger' | 'info' | 'neutral'`, not `'FILLED' | 'REJECTED'`).
- **Content projection over configuration props** where the content is genuinely arbitrary — `Card`'s `[card-footer]` slot, `PageHeader`'s `[page-header-actions]` slot, `EmptyState`'s `[empty-state-action]` slot — rather than every component trying to anticipate every possible action button in advance.
- **`input.required<T>()`** for anything the component cannot render sensibly without (`PageHeader.title`, `StatusIndicator.label`) — a missing required input is a compile-time error, not a silently-blank UI.
- Full current set: `Button`, `Card`, `PageHeader`, `PageContainer`, `LoadingSpinner`, `EmptyState`, `ErrorState`, `ConfirmDialog`, `Badge`, `StatusIndicator`, `SkeletonLoader`, plus the header-region pieces (`ThemeToggle`, `SidebarToggle`, `EnvironmentBadge`, `VersionBadge`, `UserMenu`), `ToastHost` (renders `NotificationService`'s queue — mounted once, in `ShellComponent`), and the realtime infrastructure trio (`ConnectionStatusIndicator`, `ReconnectButton`, `RealtimeHealthBadge` — Frontend Step 5). The Dashboard's own cards (`StatusCard`, `MetricCard`, `HealthCard`, `EventCard`, `QuickActionCard`, `EChart`) and Market Watch's own components (`WatchlistPanel`, `SearchBar`, `InstrumentTable`, `InstrumentDetail`, `QuoteCard`, `PriceChangeBadge`, `FavoriteButton`, `MarketStatusBadge`) live under their own `features/*/components/` instead — built for that feature, not yet proven reusable beyond it; promote one to `shared/` only once a second feature actually needs it.

## Testing

Karma + Jasmine (Angular CLI default), headless Chrome. Any spec whose dependency chain reaches `ConfigurationService` (most things, transitively via `LoggerService`) needs `provideTestAppEnvironment()` from `core/testing/app-environment.testing.ts` in its `TestBed.configureTestingModule({ providers: [...] })` — `APP_ENVIRONMENT` has no default provider outside `app.config.ts`. A test asserting on a side effect an `effect()` produces (e.g. `ThemeService` setting `data-bs-theme`) needs `TestBed.flushEffects()` first — `effect()` doesn't run synchronously on the signal write that triggered it.

## What's deliberately not here yet

No scanner, strategy, risk, orders, trades, portfolio, or reports *pages* (the Dashboard shows a live operational summary of all of these — status, counts, recent activity — but there's no dedicated page to click into yet for any of them; Market Watch, Frontend Step 6, is the first exception); no business-specific roles/permissions (the role/permission *mechanism* exists — see `core/auth/README.md` — but ships no business permission names); no feature yet receives an actual live push (the transport/subscription/routing infrastructure exists and auto-connects — see `core/realtime/README.md` — and Market Watch is genuinely wired to `RealtimeService.on('market')`, but both it and the Dashboard still poll REST on a timer since no backend feed exists; no notification center exists yet, only the count foundation); no general instrument master or backend search endpoint (Market Watch's instrument universe is scoped to one underlying's option chain — see its own README's "Known data gaps"). These are explicitly out of scope for the steps shipped so far and land in later ones, reusing everything documented above rather than replacing it.
