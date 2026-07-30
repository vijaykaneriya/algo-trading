# Dashboard Status Widgets

Reference for what each status widget on the Dashboard (`/dashboard`, `frontend/src/app/features/dashboard/`) actually means, where its value comes from, and how to read it. Every widget is presentation-only — the tone/label mapping lives in `features/dashboard/utils/status-tone.util.ts`; nothing here is computed or decided by the frontend itself.

All data is fetched by `DashboardService` (route-scoped, auto-refreshing) — see `features/dashboard/README.md` for the fetch/refresh architecture itself. This document is only about what the five top-row cards and the System Health grid mean.

---

## Application Status 

**Source**: `GET orchestrator/status` → `OrchestratorStatus.state` (`OrchestratorState`) and `.trading_enabled`.

The Trading Orchestrator's own state machine.

| Backend `state` | Shown as | Tone |
|---|---|---|
| `RUNNING` | Running | success (green) |
| `PAUSED` | Paused | warning (yellow) |
| `STARTING`, `RECOVERING`, `INITIALIZING` | Connecting | info (blue) |
| `STOPPING`, `STOPPED`, `READY` | Stopped | neutral (grey) |
| `FAILED` | Critical | danger (red) |
| *(endpoint not yet reached)* | Unknown | neutral (grey) |

The small line under the label (**"Trading enabled" / "Trading disabled"**) reflects `trading_enabled` directly — independent of `state`, since the orchestrator can be `RUNNING` with trading manually disabled.

**"Stopped"** here does not mean something is broken — it's the orchestrator's default resting state (`READY`) until it's started via `POST orchestrator/start` or `orchestrator_auto_start` is enabled in backend settings.

### How to control it

| Action | Endpoint | Effect |
|---|---|---|
| Start | `POST /api/v1/orchestrator/start` | Connects the broker, runs recovery, connects market data (if attached), **starts all 6 monitors**, sets `trading_enabled = true`, moves to `RUNNING` |
| Stop | `POST /api/v1/orchestrator/stop` | Disables trading first, waits for in-flight work, **stops all 6 monitors**, disconnects broker and market data, moves to `STOPPED` |
| Pause | `POST /api/v1/orchestrator/pause` | Only valid from `RUNNING`. Sets `trading_enabled = false` and moves to `PAUSED` — **monitors keep running** (Engine Status stays healthy; only new trading stops) |
| Resume | `POST /api/v1/orchestrator/resume` | Only valid from `PAUSED`. Sets `trading_enabled = true`, back to `RUNNING` |

**In the UI**: **Start Orchestrator** and **Stop Orchestrator** buttons live in the Dashboard's Quick Actions row, alongside Pause/Resume. Start is enabled whenever the state is startable (`READY`/`STOPPED`/`FAILED`, or nothing has loaded yet); Stop is enabled whenever it's stoppable (`STARTING`/`RUNNING`/`PAUSED`/`RECOVERING`) — exactly one of the two is ever clickable at a time. Clicking either refreshes the whole dashboard afterward, since starting/stopping affects Broker/Market/Engine/System Health too, not just this one card. Alternatively, set `orchestrator_auto_start=true` in `backend/.env` so it starts automatically on every backend boot.

---

## Broker Status

**Source**: `GET orchestrator/health` → `OrchestratorHealth.broker_connected` (`boolean | null`).

| Value | Shown as | Tone |
|---|---|---|
| `true` | Healthy | success |
| `false` | Disconnected | danger |
| `null` | Unknown | neutral |

`null` is the common case when the orchestrator hasn't been started yet or hasn't completed a health check cycle — it means "not yet reported," not "broker is down." This reflects the Dhan broker connection specifically (order placement/account access), not the market data feed — see **Market Status** below for that.

### How to control it

There is **no standalone "connect broker" endpoint** — the broker connection is entirely a side effect of the Orchestrator's own lifecycle: `broker.start()` runs as part of `POST orchestrator/start`, and `broker.stop()` runs as part of `POST orchestrator/stop`. To change Broker Status, start or stop the orchestrator (see **Application Status** above) — there's nothing to control here independently.

---

## Market Status

**Source**: `GET market/status` → `MarketStatus.state` (`MarketConnectionState`). This is `MarketDataService`'s own outbound WebSocket connection state to Dhan's live feed — a **dev-testing endpoint** per the backend route file's own docstring, not a production data source in its own right, but currently the only place this state is exposed.

| Backend `state` | Shown as | Tone |
|---|---|---|
| `CONNECTED` | Healthy | success |
| `CONNECTING`, `RECONNECTING` | Connecting | info |
| `DISCONNECTED` | Disconnected | danger |
| `STOPPING` | Stopped | neutral |
| *(endpoint not yet reached)* | Unknown | neutral |

This is specifically about the **market data feed** (ticks flowing in from Dhan) — distinct from Broker Status (order/account access) and from the frontend's own `/ws` connection to *this* backend (that one shows in the header's connection indicator, not here — see `core/realtime/README.md`).

### How to control it

| Action | Endpoint |
|---|---|
| Connect | `POST /api/v1/market/connect` |
| Disconnect | `POST /api/v1/market/disconnect` |
| Subscribe an instrument | `POST /api/v1/market/subscribe` (body: `{"instruments": [{"exchange_segment": "NSE_EQ", "security_id": "13"}], "mode": "ticker"}`) |

This is **independent of the orchestrator** — you can connect/disconnect the market feed on its own via these endpoints. It's *also* connected automatically as part of `orchestrator/start` (best-effort — a failure here doesn't stop the rest of startup) and disconnected as part of `orchestrator/stop`.

**In the UI**: **Connect Market Feed** / **Disconnect Market Feed** buttons in Quick Actions. Connect is enabled unless already `CONNECTED`/`CONNECTING`/`RECONNECTING`; Disconnect is enabled for exactly those three states. Remember this router is documented as **dev-testing only**, not the production data path.

---

## Trading Session

**Source**: `GET context/session` (Market Context Engine) → `{ session: MarketSession | null, trading_window: TradingWindowStatus | null }`.

The label is the humanized `session` value (`PRE_OPEN`, `OPENING`, `MORNING`, `MID_SESSION`, `AFTERNOON`, `CLOSING`, `POST_MARKET`) — shown as **"Unknown"** until the Market Context Engine has run at least once (its `session` field is `null` until then, even though the endpoint itself responds successfully).

The tone comes from a *different* field, `trading_window`, not from `session`:

| `trading_window` | Tone |
|---|---|
| `ALLOWED` | success |
| `CAUTION` | warning |
| `BLOCKED` | danger |
| `null` / anything else | neutral |

So it's possible to see e.g. "Mid Session" with a neutral (not green) dot if `trading_window` hasn't been populated yet — the label and the tone are read from two independent backend fields, not derived from each other.

### How to control it

| Action | Endpoint |
|---|---|
| Force an immediate refresh | `POST /api/v1/context/refresh` |
| Read current values without refreshing | `GET /api/v1/context/session` |

There's no separate "start/stop" for just the Market Context Engine — its automatic refresh cycle runs via the `context` monitor, which only runs while the orchestrator is `RUNNING` (started via `orchestrator/start`, see **Application Status**). `POST context/refresh` works independently of the orchestrator's own state and is the fastest way to populate this widget without starting everything else.

**In the UI**: a **Refresh Context** button in Quick Actions, always enabled — calls `context/refresh` then re-fetches the whole dashboard so the new session/trading-window shows up immediately.

---

## Engine Status

**Source**: `GET orchestrator/health` → `OrchestratorHealth.monitors` (`{ instrument, scanner, context, order, trade, decision }`, each a plain `boolean`).

Aggregated, not a single backend field — the frontend counts how many of the six monitor flags are `true`:

| Condition | Shown as | Tone | Detail line |
|---|---|---|---|
| all 6 running | Healthy | success | "6/6 monitors running" |
| 0 running | Critical | danger | "0/6 monitors running" |
| some but not all | Warning | warning | "X/6 monitors running" |
| `monitors` not yet available | Unknown | neutral | "No data" |

"0/6 monitors running" (Critical) is expected whenever the orchestrator hasn't been started — the six background monitors (`InstrumentMonitor`, `ScannerMonitor`, `ContextMonitor`, `OrderMonitor`, `TradeMonitor`, `DecisionMonitor`) only start as part of the orchestrator's own startup sequence.

### How to control it

All 6 monitors start and stop **together**, as part of the orchestrator's own lifecycle (`POST orchestrator/start` / `POST orchestrator/stop` — see **Application Status**). There is no per-monitor start/stop endpoint — you cannot start just the Scanner monitor while leaving the others stopped, for example. `orchestrator/pause` does **not** stop the monitors (only new trading), so Engine Status stays "Healthy" through a pause.

---

## System Health (the larger 10-item grid)

A separate, more detailed card (`SystemHealthComponent`) below the top row — ten individual health dots, most reusing the same `orchestrator/health` response the cards above already fetched (no extra API calls):

| Item | Backed by | Healthy when |
|---|---|---|
| Backend API | Whether the dashboard's own requests are succeeding at all (`backendReachable` — true unless every request has failed) | Requests are getting responses |
| Database | `database_healthy` | `true` |
| Broker | `broker_connected` | `true` (same field as **Broker Status** above) |
| Market Feed | `market_data_connected` | `true` |
| Trading Orchestrator | `healthy` (the orchestrator's own overall self-assessment) | `true` |
| Scanner | `monitors.scanner` | `true` |
| Strategy Engine | `monitors.decision` | `true` — the backend's `DecisionMonitor` covers the signal/strategy engine together with the decision engine; there is no separate signal-engine flag to read |
| Risk Engine | *(nothing)* | **Always shows "Unknown"** — no liveness signal for the Risk Engine exists anywhere in `orchestrator/health`, and the dashboard deliberately doesn't fabricate one or add an extra API call just to populate this one dot |
| Order Engine | `monitors.order` | `true` |
| Trade Engine | `monitors.trade` | `true` |

Each item independently shows **Healthy** / **Running** (success), **Warning** / **Disconnected** / **Stopped** (as appropriate), or **Unknown** — same `labelForBoolean()`/`toneForStatus()` mapping used everywhere else on the dashboard, not a bespoke scheme per item.

### How to control it

Most items follow the same controls as the widget they share a backend field with — see **Application Status** (Trading Orchestrator, Scanner, Strategy Engine, Order Engine, Trade Engine — all via `orchestrator/start`/`stop`), **Broker Status**, and **Market Status** above. Two items have no "enable/disable" of their own:

- **Backend API** — reflects whether the backend process is reachable at all; the only "control" is whether the backend server itself is running (`docker compose up backend`, or `uvicorn main:app` natively).
- **Database** — reflects whether Postgres is reachable and healthy (`GET /api/v1/db/health` for a direct check); controlled by whether Postgres itself is running (e.g. `docker compose up postgres`), not by anything in the orchestrator.
- **Risk Engine** — no control exists because no status signal exists; nothing to start/stop from the dashboard's perspective today.

---

## Quick reference: every control endpoint

Every one of these is now a real button in the Dashboard's **Quick Actions** row (`features/dashboard/components/quick-actions/`) — no `curl`/Swagger needed day-to-day. All ten buttons are always rendered; each is disabled/enabled based on current state (see each widget's own "How to control it" above for the exact gating rule), and every action re-runs a full dashboard refresh on success so every other widget picks up the change immediately, not just the one the button nominally controls.

| Widget | Quick Actions button(s) | Start / enable | Stop / disable | Read current value |
|---|---|---|---|---|
| Application Status | Start Orchestrator / Stop Orchestrator | `POST orchestrator/start` | `POST orchestrator/stop` | `GET orchestrator/status` |
| — (trading only, monitors keep running) | Pause Trading / Resume Trading | `POST orchestrator/resume` | `POST orchestrator/pause` | `GET orchestrator/status` |
| Broker Status | *(via Start/Stop Orchestrator)* | *(via orchestrator start)* | *(via orchestrator stop)* | `GET orchestrator/health` |
| Market Status | Connect Market Feed / Disconnect Market Feed | `POST market/connect` | `POST market/disconnect` | `GET market/status` |
| Trading Session | Refresh Context | `POST context/refresh` (manual) or orchestrator running (auto) | *(via Stop Orchestrator)* | `GET context/session` |
| Engine Status (all 6 monitors) | *(via Start/Stop Orchestrator)* | `POST orchestrator/start` | `POST orchestrator/stop` | `GET orchestrator/health` |
| Database health | *(no UI control)* | *(start Postgres itself)* | — | `GET db/health` |

If you'd rather call these directly instead of through the UI: every endpoint requires a bearer token (`Authorization: Bearer <token>`, obtained from `POST auth/login`) — see the root `README.md`'s **Authentication** section for how to get one. `http://localhost:8000/docs` (Swagger UI → "Authorize" with your token → "Try it out") works for any of them without writing `curl` commands.

---

## Why so much shows "Unknown" / "Disconnected" / "Critical" by default

On a freshly started backend, before the Trading Orchestrator has been started and before Dhan connectivity is established, it is **expected** to see: Application Status "Stopped," Broker/Market Status "Unknown"/"Disconnected," Trading Session "Unknown," and Engine Status "Critical (0/6 running)." None of this indicates a bug in the dashboard or the API layer — it's an accurate reflection of "nothing has been started yet." Click **Start Orchestrator** in Quick Actions (or enable `orchestrator_auto_start` in the backend's settings so it happens automatically on boot) to see these move to their healthy states — live-verified: Application Status → "Running," Market Status → "Healthy," Trading Session → populated (e.g. "Post Market"), Engine Status → "Healthy" or "Warning" depending on whether every monitor started cleanly. **Broker Status stays "Unknown" even after starting, in the default `PAPER` trading mode** — `PaperBroker` has no connection-state signal at all (unlike `DhanBroker`), so this is expected, not a failure.
