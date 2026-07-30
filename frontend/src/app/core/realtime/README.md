# core/realtime

Frontend Step 5's real-time communication foundation. Presentation code and every future feature module talk to **`RealtimeService`** only — everything else here is an implementation detail it orchestrates. "Future modules must never open their own WebSocket connections" is enforced by this being the one place a socket is ever constructed.

## Architecture

```
Application (feature modules, components — none exist yet)
        │  reads/calls RealtimeService only
        ▼
RealtimeService          — connect()/disconnect()/reconnect()/subscribe()/on(), the one façade
        │  orchestrates, never duplicates state; auto-connects/disconnects on AuthService.isAuthenticated()
        ▼
ConnectionManager          SubscriptionManager          EventRouter
  socket lifecycle,          topic/channel tracking,       parses inbound messages,
  reconnect backoff,         reference-counted,            routes by category,
  heartbeat                  resends on recovery           bounded recent-event history
        │                           │                           │
        └──────────────┬────────────┴──────────────┬────────────┘
                        ▼                            ▼
              WEBSOCKET_CTOR (injection token)   Angular Signals (state) / RxJS (event streams)
                        │
                        ▼
                 Backend (no WS endpoint exists yet — see "Current backend reality" below)
```

Every arrow is a real dependency, not a suggestion — `SubscriptionManager` cannot construct a socket, `EventRouter` has no idea what "subscribe" means, and nothing outside `ConnectionManager` ever calls `new WebSocket(...)` or reads `TokenService` to build a connection URL directly.

**Why signals for state, RxJS for streams**: `ConnectionState`, `ConnectionHealth`, `ReconnectAttempts`, `SubscribedChannels` are all "what's true right now" — signals. Inbound messages and per-category events are discrete occurrences a consumer reacts to as they happen, not a single current value — `Subject`/`Observable` (the same distinction this codebase already draws for HTTP responses and router events). `EventRouter.recentEvents` is the one exception: a signal *of a bounded array*, for a future "recent activity" display that wants to read current state rather than subscribe to a stream.

**Why this mirrors `core/auth`**: `RealtimeService` re-exporting signals from `ConnectionManager`/`SubscriptionManager`/`EventRouter` — never copying them — is the exact pattern `AuthService` uses over `TokenService`/`SessionService`/`UserContextService` (Frontend Step 3). One place each fact lives; the façade is where behavior lives.

## Connection Lifecycle

`ConnectionState` (`models/connection-state.model.ts`) is one of 8 values:

```
disconnected ──connect()──▶ connecting ──open──▶ recovering ──all subs resent──▶ connected
     ▲                          │                                                   │
     │                     (fails/times out)                                   unexpected close
     │                          ▼                                                   │
     │                     reconnecting ◀──────────────────────────────────────────┘
     │                          │
     │                 (maxAttempts exhausted)
     │                          ▼
     └──manual reconnect()── failed

connected/recovering/reconnecting/connecting ──disconnect()──▶ closing ──close event──▶ closed
```

- **`recovering` vs `connected`**: the socket is technically open the instant `onopen` fires, but `ConnectionManager` deliberately holds state at `'recovering'` until `SubscriptionManager` has resent every active subscription (or confirmed there are none) and calls `markRecovered()`. This is what makes "resubscribe after reconnect" automatic and gives `isConnected`/`RealtimeService.isConnected()` a real, observable distinction between "socket open" and "fully operational again."
- **`failed` vs `closed`**: `failed` means automatic reconnection gave up after `reconnect.maxAttempts` (0 = unlimited — never gives up on its own); `closed` means a deliberate `disconnect()` (or the backend closing a socket that was never asked to reconnect). `ReconnectButtonComponent` is only enabled for `failed`/`disconnected`/`closed` — never mid-automatic-retry, so a manual click can't race the loop `ConnectionManager` already owns.
- **Reconnect backoff**: `delay = min(initialDelayMs * backoffMultiplier ^ attempts, maxDelayMs)`, all four numbers plus `maxAttempts` configurable (`RealtimeConfig.reconnect`, defaults in `core/constants/realtime.constants.ts`). `reconnect()` (manual) always resets the attempt counter and retries immediately, even from `'failed'`.
- **Connection timeout**: a `connectionTimeoutMs` timer forces the socket closed (triggering the normal reconnect path) if `onopen` never fires — a hung TCP handshake doesn't leave the app stuck in `'connecting'` forever.
- **Heartbeat**: `ConnectionManager` sends `heartbeat.pingMessage` (configurable — "do not assume the backend heartbeat format") every `heartbeat.intervalMs`, and treats **any** inbound message, not specifically a recognized "pong", as proof of life — the real backend's reply shape isn't known yet, and this stays correct regardless of what it turns out to be. No message of any kind within `heartbeat.timeoutMs` forces the socket closed, which triggers the same reconnect path as any other unexpected close. `connectionHealth` (`'healthy' | 'degraded' | 'unhealthy' | 'unknown'`) is a `computed()` derived from how stale the last heartbeat is relative to `intervalMs`/`timeoutMs` — a coarser, at-a-glance read than `connectionState` (`RealtimeHealthBadgeComponent` shows this; `ConnectionStatusIndicatorComponent` shows the raw state).

## Subscription Model

`SubscriptionManager` is the **only** thing that ever sends a `subscribe`/`unsubscribe` message over the wire. `Subscription` (`models/subscription.model.ts`) is reference-counted (`subscriberCount`) keyed by `subscriptionKey(topic, channel?)` (`channel ? "${topic}:${channel}" : topic`):

- `subscribe('market', 'NIFTY')` called twice (e.g. by two independent features) shares one wire subscription — the second call only increments `subscriberCount`, no second `subscribe` message is sent.
- `unsubscribe('market', 'NIFTY')` only sends the `unsubscribe` message once `subscriberCount` reaches zero — an early caller unsubscribing doesn't kill a still-interested caller's data.
- **Resubscribe after reconnect** is automatic: a constructor `effect()` watches `ConnectionManager.state()` and calls `resubscribeAll()` (resending every tracked subscription) the moment state becomes `'recovering'` — a feature module never needs to remember to redo this itself. `resubscribeAll()` unconditionally calls `markRecovered()` afterward (even with zero subscriptions), which is what lets a fresh connection with nothing to resubscribe still reach `'connected'`.
- `subscribedChannels` (the spec's `SubscribedChannels` signal) is a `computed()` over the tracked subscription keys.
- User-specific subscriptions (e.g. "only this trader's order fills") aren't implemented — the mechanism (`subscribe(topic, channel)`) already supports it the moment a feature needs `subscribe('order', userId)`; nothing here changes.

## Event Routing

`EventRouter` is the **only** place a raw inbound message is parsed — "components should subscribe through services rather than parsing raw messages." `RawRealtimeMessage` (`models/realtime-event.model.ts`) documents the assumed wire shape (`{ category, type, payload }`); a real backend's actual shape may differ and this is the one function (`EventRouter.parse()`) that would need to change.

Every category from the spec is a value of `RealtimeEventCategory`: `market | trade | order | risk | strategy | broker | system | notification`. Parsing never throws and a malformed/unrecognized message never reaches a consumer:

| Problem | Handling |
|---|---|
| Not valid JSON | logged at `warn` (genuinely worth noticing), dropped |
| Valid JSON, unrecognized/missing `category` | logged at `debug` — routine, not alarming (this is also what an unrecognized future backend pong-like reply looks like), dropped |
| Valid `category`, missing/empty `type` | logged at `warn`, dropped |
| Anything else | becomes a `RealtimeEventEnvelope { category, type, payload, receivedAt }` |

A feature module consumes events via `RealtimeService.on(category): Observable<RealtimeEventEnvelope>` — forward-only, nothing retroactive (read `incomingEvents()`, a signal bounded to `REALTIME_EVENT_HISTORY_SIZE` = 100, for recent history). `RealtimeService.notificationCount` is the one category (`'notification'`) that also drives a foundation-only counter, incremented in the constructor and cleared via `resetNotificationCount()` — see "Notification Foundation" below.

## Notification Foundation

Per spec: prepare reusable interfaces, do not build a notification center yet. `notificationCount` (unseen `'notification'`-category events) is the only piece that exists — no dropdown, no toast wiring, no persistence. A future notification center calls `RealtimeService.on('notification')` for the stream and `resetNotificationCount()` when the operator opens it; nothing in `core/realtime` needs to change.

## Current backend reality

**No WebSocket/SSE endpoint exists on the backend today** — verified by inspecting the backend source, not assumed. `MarketDataService` only connects *outward* to Dhan's own feed; `RiskPublisher`/`ContextPublisher`/`DecisionPublisher` are in-process audit-history classifiers, not network pub-sub. `RealtimeService.connect()` is genuinely wired and will genuinely attempt a connection, fail, and retry with backoff against today's backend — the same "real code, honestly failing against a not-yet-built endpoint" pattern this project used for `AuthService.login()` before Backend Step 15 added the real route. Live-verified: after logging in, the header's connection indicator cycles `connecting → reconnecting → connecting → ...` with backoff, the app stays fully interactive, and nothing throws.

## Extension points — how a future feature module uses this

- **Read connection state for a UI element**: `inject(RealtimeService).connectionState()` / `.connectionHealth()` / `.isConnected()` — never `ConnectionManager` directly.
- **Subscribe to live data**: `inject(RealtimeService).subscribe('market', symbol)` on init, `.unsubscribe('market', symbol)` on destroy, `.on('market').subscribe(envelope => ...)` to react. Reference counting means two components subscribing to the same symbol is safe and cheap.
- **Narrow a payload**: `envelope.payload` is `unknown` by design — a feature defines its own type guard (`isMarketTickPayload(payload): payload is MarketTickPayload`) the same way `AuthUser` narrows `RawAuthUser` today. `core/realtime` has no business-domain knowledge and shouldn't gain any.
- **Add a new event category**: extend `RealtimeEventCategory` (`models/realtime-event.model.ts`) — `EventRouter.on()` and the parse/validate logic need no other change.
- **Adapt to the real backend's actual wire format once it exists**: `EventRouter.parse()` (message shape) and `ConnectionManager`'s heartbeat handling (already format-agnostic) are the only two places that would need to change.
- **Swap the transport** (SSE/SignalR/message queue later): `ConnectionManager` is the one class that knows "WebSocket" — it depends on `WEBSOCKET_CTOR` (an injection token providing the constructor, not an instance, since a new socket is created per connection attempt) rather than the global directly. A future transport swap replaces `ConnectionManager`'s internals behind the same public shape (`state`, `connect()`, `disconnect()`, `send()`, `onMessage`); `SubscriptionManager`, `EventRouter`, and `RealtimeService` don't need to know or care.
- **Testing**: `core/realtime/testing/fake-websocket.ts` (`FakeWebSocket`) mirrors this codebase's `FakeWindow` pattern — provide it via `{ provide: WEBSOCKET_CTOR, useValue: FakeWebSocket }` and drive lifecycle explicitly with `simulateOpen()`/`simulateMessage()`/`simulateError()`/`simulateClose()`.

## Infrastructure components

`shared/components/`: `ConnectionStatusIndicatorComponent` (raw `connectionState`, mounted in `HeaderComponent` — see below), `ReconnectButtonComponent` (manual retry, disabled during automatic attempts), `RealtimeHealthBadgeComponent` (coarser `connectionHealth`). All three inject `RealtimeService` only — infrastructure, not business widgets (no Market/Scanner/Trades/Orders/Portfolio UI here, by design, this step).

**Why `HeaderComponent` injects `ConnectionStatusIndicatorComponent` at all**: Angular only constructs a `providedIn: 'root'` service when something first injects it. No business feature exists yet to consume `RealtimeService`, so without this, its auth-driven auto-connect `effect()` would simply never run. Mounting the indicator in `HeaderComponent` (rendered for every authenticated route via `ShellComponent`) is what makes the connection genuinely live rather than dead code waiting for a future feature — consistent with this project's "placeholder ≠ non-functional" precedent from earlier steps.
