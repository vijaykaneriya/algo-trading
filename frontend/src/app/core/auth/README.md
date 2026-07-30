# core/auth

Frontend Step 3's authentication and authorization foundation. Presentation code (LoginComponent, guards, `UserMenuComponent`, a future feature) talks to **`AuthService`** only — everything else here is an implementation detail `AuthService` orchestrates.

## Architecture

```
Presentation (LoginComponent, guards, UserMenuComponent, ...)
        │  reads/calls AuthService only
        ▼
AuthService            — login()/logout()/restoreSession(), the one façade
        │  orchestrates, never duplicates state
        ▼
AuthorizationService    — hasRole()/hasPermission()/... (reads UserContextService)
SessionService          — status signal, restore()/activate()/expire()
UserContextService      — currentUser signal + derived roles/permissions/displayName
        │
        ▼
TokenService            — the only thing that touches token storage
        │
        ▼
StorageService (core/services) — localStorage/sessionStorage, JSON-safe
        │
        ▼
ApiService (core/api) → authTokenInterceptor / errorInterceptor → HttpClient → Backend
```

Every arrow is a real dependency, not a suggestion — `AuthorizationService` cannot see a token, `TokenService` has no idea what a "role" is, and nothing outside `TokenService` ever calls `localStorage.getItem('atp.auth.access-token')` directly.

## Token flow

1. **Login**: `AuthService.login()` posts to `auth/login` via `ApiService`. On success, `TokenService.setTokens()` persists the access/refresh token (tier — `localStorage` vs `sessionStorage` — decided by the `rememberMe` flag), `UserContextService.setUser()` stores the mapped user, `SessionService.activate()` flips `status` to `'authenticated'`.
2. **Every subsequent request**: `authTokenInterceptor` (`core/interceptors/auth-token.interceptor.ts`) reads `TokenService.getAccessToken()` and attaches `Authorization: Bearer <token>` — components never read a token to do this themselves.
3. **App startup**: `provideAppInitializer` in `app.config.ts` calls `AuthService.restoreSession()` (→ `SessionService.restore()`) **before the router's first navigation**. If a token is persisted and not locally known to be expired, it's validated against `GET auth/me`; success restores the user, failure clears everything. This is why guards never see `SessionService.status() === 'restoring'` — by the time any guard runs, restoration has already settled.
4. **A 401 from any endpoint other than `auth/login`/`auth/logout`/`auth/me`** (which each own their own failure handling) is treated centrally by `errorInterceptor` as "this session is no longer valid" — it calls `AuthService.logout()`, which clears everything and redirects to `/login`. A **403** is a friendly toast, not a logout (the user is still who they are, just not allowed to do that one thing).
5. **Logout**: `AuthService.logout()` clears `TokenService`/`UserContextService`/`SessionService` state **synchronously and unconditionally**, fires a best-effort `POST auth/logout` (its outcome is ignored), and navigates to `/login`. A user pressing "Log out" is logged out locally even if the network call never resolves.
6. **Refresh tokens** are stored (`TokenService.getRefreshToken()`) but `core/interceptors/refresh-token.interceptor.ts` remains an unregistered placeholder — per this step's scope ("do not implement refresh logic unless backend supports it"), since there is currently no backend refresh endpoint to call. Wiring it later is: implement the interceptor's retry-once-after-refresh logic and add it to `app.config.ts`'s interceptor chain — no other file changes.

**No component ever reads a token.** `TokenService` is the only consumer of `STORAGE_KEYS.accessToken`/`refreshToken`/`tokenExpiresAt`.

## Route protection

Four guards (`core/guards/`), all `CanActivateFn`s returning a `UrlTree` redirect rather than calling `router.navigate()` imperatively (so the in-progress navigation itself redirects, not a second one racing it):

| Guard | Checks | On failure |
|---|---|---|
| `authGuard` | `AuthService.isAuthenticated()` | → `/login?redirectTo=<attempted url>` |
| `guestGuard` | the inverse — only on `/login` | already authenticated → `/` |
| `roleGuard(...roles)` | `AuthorizationService.hasAnyRole()` | unauthenticated → `/login`; authenticated but missing every role → `/403` |
| `permissionGuard(...perms)` | `AuthorizationService.hasAllPermissions()` | same as `roleGuard` |

`app.routes.ts` applies `authGuard` once, at `ShellComponent`'s route — every route nested under it inherits the protection for free. A feature route needing more adds `canActivate: [roleGuard('administrator')]` (or `permissionGuard(...)`) alongside it.

**Gotcha already hit once, worth knowing**: build a guard's redirect target as `router.createUrlTree([\`/${SEGMENT}\`])` — a single command string — not `router.createUrlTree(['/', SEGMENT])`. The two-element form silently breaks when `SEGMENT` is `''` (the app root), producing a broken URL that falls through to the 404 catch-all instead of `/`. Verified live in a real browser; `guest.guard.spec.ts` now asserts the resolved path, not just "is a UrlTree", specifically to catch a regression here.

## Permission model

`Role` (`core/models/role.model.ts`) is a closed union — `'administrator' | 'trader' | 'risk-manager' | 'viewer'` — foundation access tiers, not business concepts. `Permission` (`core/models/permission.model.ts`) is deliberately an open `string` — this step ships the *mechanism* (`AuthorizationService.hasPermission()`, `permissionGuard`) and zero permission names of its own. A future feature module defines and checks its own strings (e.g. `'reports:view'`) through that same mechanism; `core/auth` never needs to change when one is added. `auth-user.mapper.ts`'s `toAuthUser()` narrows a backend's raw `roles: string[]` to known `Role`s only — an unrecognized/typo'd role string is dropped, not trusted as-is.

## Session management

`SessionService.status` is a `SessionStatus` (`'restoring' | 'authenticated' | 'unauthenticated' | 'expired'`), not a plain boolean — `'restoring'` exists so the app can distinguish "still validating a persisted token" from a settled "not logged in" (without it, a hard refresh on a protected route would flash a login redirect even for an already-authenticated user). `IdleSessionService` is a **foundation only**: it tracks real activity (`mousedown`/`keydown`/`touchstart`/`scroll`) and exposes working `isIdle`/`isIdleWarning` signals, but nothing subscribes to them to force a logout — that policy decision (what "idle" should mean for a trading session, whether it's wanted at all) needs a real product/backend requirement this step doesn't have.

## Multi-Factor Authentication

No MFA screens exist. The extension point is `LoginResponse` (`core/models/login-credentials.model.ts`) and `AuthService.login()`'s return type — a backend that starts returning an "MFA challenge required" response instead of tokens would have `AuthService.login()` return that challenge instead of completing, and a future `MfaChallengeComponent` would own prompting for and submitting the second factor. Nothing about `TokenService`/`SessionService`/the guards needs to change for that.

## Extension points — how a future feature module uses this

- **Protect a route**: add `canActivate: [roleGuard('trader')]` or `[permissionGuard('orders:manage')]` to its route entry.
- **Show/hide UI**: `inject(AuthorizationService).hasPermission('orders:manage')` — same mechanism the guards use, for a button/menu item rather than a whole route.
- **Read the current user**: `inject(AuthService).currentUser()` (a `Signal<AuthUser | null>`) for display — never `UserContextService`/`TokenService` directly.
- **New permission strings**: just start calling `hasPermission('your:new:permission')` — nothing in `core/auth` needs a change; the backend is the source of truth for which permissions a user actually has.
