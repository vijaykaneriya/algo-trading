# Algo Trading Platform — Backend

Personal Algorithmic Trading Platform built with **FastAPI** + **Python 3.13**.

---

## Quick Start (Docker) — start the whole app in one shot

The fastest way to run **backend + frontend + PostgreSQL together**, with no local Python/Node/Postgres install required. `docker-compose.yml` (project root), `backend/Dockerfile`, and `frontend/Dockerfile` define this stack — everything runs in dev mode (`uvicorn --reload`, `ng serve`), and your local source edits reload live inside the containers via bind mounts, so your normal edit workflow doesn't change.

### Prerequisites

- Docker installed and the daemon running.
- Your user account must be in the `docker` group (otherwise every `docker` command fails with `permission denied ... docker.sock`):
  ```bash
  sudo usermod -aG docker $USER
  # Then either:
  newgrp docker          # refresh the current shell's group membership, OR
  # fully log out of your desktop session and back in if newgrp doesn't take effect
  ```
  Verify with `docker ps` — it should print a table (even an empty one), not a permission error.

### 1. Build and start everything

From the project root:

```bash
docker compose up --build
```

First run takes a few minutes (installs Python packages into the backend image, `npm ci` into the frontend image). Leave it running in the foreground to watch logs from all three services, or start it detached:

```bash
docker compose up --build -d
docker compose logs -f          # follow logs for all services
docker compose logs -f backend  # or just one service (backend / frontend / postgres)
```

The backend container automatically waits for Postgres to report healthy, then runs `alembic upgrade head` before starting `uvicorn` — the schema is created on first boot, no manual migration step needed.

### 2. Seed a test user (one-time, per database)

There's no registration screen/API by design (see **Authentication** below) — create a user directly:

```bash
docker compose exec backend python scripts/create_user.py \
  --username jdoe --email jdoe@example.com \
  --display-name "Jane Doe" --role trader --password hunter22
```

### 3. Open the app

| What | URL |
|---|---|
| Frontend | http://localhost:4200 |
| Backend interactive API docs | http://localhost:8000/docs |
| Backend health check | http://localhost:8000/health |

Log in with the username/password you seeded above.

### Everyday commands

| Action | Command |
|---|---|
| Start (containers already built) | `docker compose up` (or `-d` to detach) |
| Stop everything | `docker compose down` (containers removed, **data volume kept** — Postgres data survives) |
| Stop and also wipe the database | `docker compose down -v` |
| Rebuild after `requirements.txt` / `package.json` changes | `docker compose up --build` |
| Check what's running (project-scoped — won't show unrelated containers from other projects) | `docker compose ps` |
| View logs for one service | `docker compose logs -f backend` |
| Open a shell inside a container | `docker compose exec backend bash` |
| Run backend tests inside the container | `docker compose exec backend pytest` |
| Restart just one service | `docker compose restart frontend` |

### Troubleshooting

- **`permission denied while trying to connect to the docker API`** — your user isn't in the `docker` group yet; see Prerequisites above.
- **A service shows status `Created` in `docker compose ps -a` but never `Up`, and has no port reachable** — it was created but never actually started (e.g. an earlier `docker compose up` got interrupted partway through). Force it to recreate cleanly:
  ```bash
  docker compose up -d --force-recreate <service-name>
  ```
- **Frontend loads but API calls fail** — confirm the backend is actually healthy first: `curl http://localhost:8000/health`. If that fails, check `docker compose logs backend` — the most common cause is Postgres not yet healthy when the backend started (the `depends_on: condition: service_healthy` in `docker-compose.yml` should prevent this, but a `docker compose up -d backend` run in isolation, skipping postgres, can hit it).
- **Login says "Incorrect username/email or password"** — the backend and database are working, but the user hasn't been seeded yet (step 2 above); this is a normal 401, not a connectivity problem.

---

## Architecture

```
backend/
├── main.py                        # Uvicorn entry point
├── requirements.txt               # Python dependencies
├── .env                           # Local secrets (git-ignored)
├── .env.example                   # Safe template committed to repo
│
└── src/
    ├── api/
    │   ├── app.py                 # FastAPI factory (CORS, error handler, health check)
    │   ├── dependencies/          # FastAPI dependency injection providers
    │   └── v1/
    │       └── routes/            # Feature routers (added per step)
    │
    ├── core/
    │   ├── config.py              # pydantic-settings — all env var config
    │   ├── logging.py             # Loguru setup + stdlib interception
    │   └── exceptions.py          # AppError hierarchy
    │
    ├── domain/
    │   ├── entities/              # Pure business entities (no framework deps)
    │   │   ├── instrument_metadata.py  # InstrumentMetadata, InstrumentStatus, SubscriptionStatus
    │   │   ├── watchlist.py            # WatchlistSnapshot (added/removed/updated diff)
    │   │   ├── instrument_event.py     # InstrumentEvent / InstrumentEventType
    │   │   ├── candidate_instrument.py # CandidateInstrument, FilterResult, ValidationStatus
    │   │   ├── scanner_result.py       # ScannerResult (ranked candidates + rejected + diff)
    │   │   ├── scanner_event.py        # ScannerEvent / ScannerEventType
    │   │   ├── scanner_statistics.py   # ScannerStatistics (immutable aggregate-counter snapshot)
    │   │   ├── market_session.py       # MarketSession, TradingWindowStatus
    │   │   ├── market_trend.py         # TrendDirection
    │   │   ├── market_volatility.py    # VolatilityLevel
    │   │   ├── market_momentum.py      # MomentumState
    │   │   ├── market_health.py        # MarketHealth, GapDirection, RangeState, VolumeParticipation
    │   │   ├── expiry_context.py       # ExpiryContext, ExpiryContextType
    │   │   ├── context_score.py        # ContextScore, ContextScoreLabel, ContextStatus
    │   │   ├── context_snapshot.py     # ContextSnapshot (the full Market Context Engine output)
    │   │   ├── context_event.py        # ContextEvent / ContextEventType
    │   │   ├── decision.py             # DecisionStatus, DecisionRequest, DecisionRuleResult
    │   │   ├── decision_result.py      # DecisionResult (the full Decision Engine output)
    │   │   ├── decision_event.py       # DecisionEvent / DecisionEventType
    │   │   ├── execution.py            # ExecutionResult, ExecutionPhase (Order Execution Engine, Step 12)
    │   │   └── execution_event.py      # ExecutionEvent / ExecutionEventType
    │   └── interfaces/            # Abstract contracts: repositories, Strategy, IBroker, IRiskManager,
    │                              # InstrumentProvider, MarketScanner, ScannerFilter, DecisionRule,
    │                              # WatchlistSource, ExpirySource, MarketContextProvider,
    │                              # CandidateSource (Protocols)
    │
    ├── services/                  # Application use-cases / orchestrators
    │   ├── strategies/            # Concrete Strategy plugins (Demo, EMA, RSI, ...) — tick-driven
    │   ├── indicators/            # Concrete indicator calculators (SMA, EMA, RSI, MACD, ATR, VWAP)
    │   ├── signal_evaluators/     # Concrete SignalEvaluator plugins (EMA_9_21_RSI_VWAP, ...) — batch-driven
    │   ├── brokers/                # Concrete IBroker plugins — PaperBroker + DhanBroker (live)
    │   ├── risk_rules/            # Concrete RiskRule plugins (10 Step-11 rules + 22 Step-10.9 rules, grouped by theme)
    │   ├── candle_builder.py      # Live ticks -> completed OHLCV candles
    │   ├── signal_engine.py       # Candles + indicators -> BUY_CALL / BUY_PUT / HOLD
    │   ├── live_signal_router.py  # MarketDataService ticks -> CandleBuilder -> IndicatorService -> SignalEngine, opt-in (Step 14.2)
    │   ├── decision_monitor.py    # SignalEngine.on_signal -> DecisionEngine.evaluate, the 6th orchestrator-coordinated monitor, callback- not poll-driven (Step 14.2)
    │   ├── trading_engine.py      # Signals -> orders, via IBroker only
    │   ├── execution_configuration.py  # ExecutionConfiguration — retry/timeout/polling tunables (Step 12)
    │   ├── order_execution_engine.py   # Approved OrderRequest -> broker order -> tracked to a terminal state (Step 12)
    │   ├── order_monitor.py       # Background asyncio loop polling in-progress executions (Step 12, not auto-started)
    │   ├── risk_manager.py        # Proposed trade -> APPROVED/REJECTED/WAIT, independent of Signal Engine and Broker
    │   ├── risk_manager_config.py # RiskManagerConfig — every configurable limit (Step 11 + Step 10.9 extensions)
    │   ├── risk_cache.py          # Decision history + portfolio-snapshot cache (Step 10.9)
    │   ├── risk_scorer.py         # 5-factor weighted 0-100 risk score (Step 10.9)
    │   ├── risk_publisher.py      # RiskApproved/Rejected/Warning/LimitReached/MarginLow/DailyLimitReached events (Step 10.9)
    │   ├── trade_states.py        # State Pattern: OpenTradeState / PartiallyExitedTradeState (untouched by Step 13.1)
    │   ├── trade_management_engine.py  # Post-execution lifecycle: SL/target/trailing/breakeven/partial/recovery + events, ladder, archival, manual overrides (Step 13.1)
    │   ├── trade_monitor.py       # Background asyncio loop driving TradeManagementEngine, + persistence hook + archive cadence (Step 13.1, still not auto-started)
    │   ├── stop_loss_strategies.py     # Fixed/Trailing/Breakeven StopLossStrategy (Step 13.1)
    │   ├── target_strategies.py        # Single/Multiple/RiskReward/Percentage/TimeBased TargetStrategy (Step 13.1)
    │   ├── persistence_service.py # The ONLY caller of UnitOfWork for business trading data
    │   ├── audit_service.py       # Audit trail: order modify/cancel, trade entry, system errors, config changes
    │   ├── database_admin_service.py  # DB health/backup/restore/statistics
    │   ├── recovery_service.py    # Startup recovery (honestly scoped) — invoked by TradingOrchestrator.start() as of Step 14.1 (previously built but never wired up)
    │   ├── trading_orchestrator.py     # TradingOrchestrator — state machine, lifecycle sequencing, monitor coordination, session, health, opt-in event routing (Step 14.1)
    │   ├── orchestrator_config.py      # OrchestratorConfig (Step 14.1)
    │   ├── risk_context_builder.py     # RiskContext construction, extracted from routes/risk.py so the orchestrator and the route share one implementation (Step 14.1)
    │   ├── instrument_selection_config.py  # InstrumentSelectionConfig — all tunables, mutable (POST /instrument/config)
    │   ├── instrument_cache.py    # TTL cache for expiry lists + option chain responses
    │   ├── expiry_resolver.py     # Pure: current weekly expiry + rollover detection
    │   ├── strike_calculator.py   # Pure: ATM strike + surrounding strike ladder
    │   ├── instrument_validator.py     # Per-instrument sanity checks + duplicate detection
    │   ├── option_chain_manager.py     # Option chain -> validated InstrumentMetadata list
    │   ├── watchlist_manager.py   # Keyed watchlist state + added/removed/updated diffing
    │   ├── subscription_manager.py     # Watchlist diff -> MarketDataService subscribe/unsubscribe
    │   ├── underlying_price_provider.py  # Latest spot price + staleness tracking
    │   ├── instrument_selection_engine.py  # Orchestrator: spot -> expiry -> strikes -> chain -> watchlist -> subscriptions
    │   ├── instrument_monitor.py  # Background asyncio loop driving InstrumentSelectionEngine
    │   ├── scanner_filters/       # Concrete ScannerFilter plugins (7 pipeline stages)
    │   ├── scanner_configuration.py    # ScannerConfiguration — all tunables, mutable (POST /scanner/config)
    │   ├── scanner_cache.py       # Score cache (fingerprint + TTL) + bounded price-history buffer
    │   ├── scanner_context.py     # Per-run context passed to every filter/scorer (config, cache, ATM, now)
    │   ├── scanner_pipeline.py    # Pipeline Pattern — ordered filters, short-circuit on first rejection
    │   ├── candidate_scorer.py    # 7-factor weighted scoring (liquidity/volume/premium/spread/stability/freshness/ATM)
    │   ├── scanner_market_data_adapter.py  # Live bid/ask/volume/OI via its own MarketDataService subscription
    │   ├── scanner_engine.py      # Orchestrator: watchlist -> filter -> score -> rank -> events (implements MarketScanner)
    │   ├── scanner_monitor.py     # Background asyncio loop driving ScannerEngine
    │   ├── context_configuration.py    # ContextConfiguration — all tunables, mutable (POST /context/config)
    │   ├── context_time_utils.py  # Private IST wall-clock conversion (own copy — see file docstring)
    │   ├── context_cache.py       # Current snapshot + bounded history ring buffer + staleness TTL
    │   ├── market_session_analyzer.py  # Wall-clock -> MarketSession + TradingWindowStatus
    │   ├── trend_analyzer.py      # Configurable fast/slow EMA spread -> TrendDirection
    │   ├── volatility_analyzer.py # ATR% (or external VIX-style reading) -> VolatilityLevel
    │   ├── momentum_analyzer.py   # Configurable-lookback rate of change -> MomentumState
    │   ├── market_health_analyzer.py   # Gap / range / volume / stability / trend-continuation diagnostics
    │   ├── context_scorer.py      # 5-factor weighted 0-100 score + FAVORABLE/NEUTRAL/UNFAVORABLE status
    │   ├── context_analyzer.py    # Composes all 5 analyzers + scorer + expiry classification -> ContextSnapshot
    │   ├── context_publisher.py   # Diffs snapshots -> publishes only on meaningful change
    │   ├── market_context_data_provider.py  # Rolling historical-candle window for the underlying (own Dhan client)
    │   ├── market_context_engine.py    # Orchestrator: candles -> analyze -> diff -> cache -> events
    │   ├── context_monitor.py     # Background asyncio loop driving MarketContextEngine
    │   ├── decision_rules/        # Concrete DecisionRule plugins (6 pipeline stages)
    │   ├── decision_configuration.py   # DecisionConfiguration — all tunables, mutable (POST /decision/config)
    │   ├── decision_context.py    # Per-evaluate() bundle: candidate, market context, position, orders, wallet
    │   ├── decision_cache.py      # Current decision + history + duplicate/cooldown/pending-hold bookkeeping
    │   ├── decision_validator.py  # "Validate Input" — structural correctness, before any DecisionRule runs
    │   ├── decision_pipeline.py   # Pipeline Pattern — ordered rules, short-circuit, WAIT vs REJECTED
    │   ├── confidence_scorer.py   # 4-factor weighted 0-100 confidence score
    │   ├── decision_publisher.py  # Diffs decisions -> DecisionCreated/Approved/Rejected/Updated/Expired
    │   └── decision_engine.py     # Orchestrator: gathers scanner+context+broker state -> pipeline -> events
    │
    └── infrastructure/
        ├── database/
        │   ├── base.py            # Declarative Base + UUID/timestamp/soft-delete mixins
        │   ├── engine.py          # Async engine + session factory
        │   ├── unit_of_work.py    # UnitOfWork — one transaction, every repository
        │   └── models/            # 13 SQLAlchemy ORM models (trading, account, config, audit)
        ├── dhan/                  # Dhan API httpx client + WebSocket market feed
        │   └── instrument_provider.py  # DhanInstrumentProvider — option chain + expiry list via Dhan API
        └── repositories/          # 9 repositories — the only classes that execute SQL

backend/alembic/                   # Async migrations (env.py targets Base.metadata, reads DATABASE_URL from Settings)
```

---

## Setup

### Prerequisites
- Python 3.13+
- `python3-venv` package

```bash
# Install venv package if missing (Ubuntu/Debian)
sudo apt-get install python3-venv python3-pip
```

### First-time setup

```bash
cd backend

# 1. Create virtual environment
python3 -m venv .venv

# 2. Activate it
source .venv/bin/activate          # Linux / macOS
# .venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your local .env
cp .env.example .env
# Edit .env if needed (defaults work for development)
```

### Run the server

```bash
# Make sure the venv is active
source .venv/bin/activate

uvicorn main:app --reload
```

### Verify it works

```bash
curl http://localhost:8000/health
# Expected: {"status":"ok","env":"development"}
```

- **Interactive API docs:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

---

## Database

Requires a running PostgreSQL instance. Set `DATABASE_URL` in `.env` (see `.env.example`), then:

```bash
cd backend
source .venv/bin/activate

# Apply every migration up to the latest
alembic upgrade head

# Check current schema version
alembic current

# Full migration history
alembic history

# Roll back one migration
alembic downgrade -1

# Roll back everything (drops all tables — destructive)
alembic downgrade base

# After changing a model in src/infrastructure/database/models/,
# generate the next migration automatically:
alembic revision --autogenerate -m "describe the change"
# Always read the generated file before applying it — autogenerate can
# miss things (renamed columns look like drop+add) and occasionally
# emits a file needing a small manual fix (e.g. a missing `Text` import
# when a JSONB(astext_type=Text()) variant is involved — check this).
```

Verify: `curl http://localhost:8000/api/v1/db/health` → `{"healthy": true, "dialect": "postgresql"}`.

---

## Authentication

Every API route except `/health` and `POST /api/v1/auth/login` requires a JWT bearer token (`Authorization: Bearer <token>`) — see `src/api/app.py`'s `include_router(..., dependencies=[Depends(get_current_user)])` calls, and the docstrings in `src/services/auth_service.py` and `src/api/dependencies/auth.py`, for the full architecture.

```bash
# 1. Set JWT_SECRET_KEY in .env (see .env.example) — required, no default:
python -c "import secrets; print(secrets.token_urlsafe(64))"

# 2. Apply the users-table migration (part of `alembic upgrade head` above)

# 3. There is no registration API by design — create the first user via:
cd backend
python scripts/create_user.py --username admin --email admin@example.com \
    --display-name Administrator --role administrator

# 4. Log in
curl -X POST http://localhost:8000/api/v1/auth/login \
    -H "Content-Type: application/json" \
    -d '{"username_or_email": "admin", "password": "<what you set>"}'
# → {"access_token": "...", "token_type": "bearer", "expires_in": 1800, "user": {...}}

# 5. Call any protected endpoint
curl http://localhost:8000/api/v1/risk/config -H "Authorization: Bearer <access_token>"
```

Roles are a foundation only (`administrator` / `trader` / `risk-manager` / `viewer`) — no route currently checks a specific role/permission beyond "is authenticated"; that's each future feature's own decision to make.

---

## Real-Time WebSocket (`/ws`)

The server side of the Angular frontend's Real-Time Communication Foundation (`frontend/src/app/core/realtime/README.md`) — before this existed, the frontend was genuinely (and correctly) retrying forever against an endpoint that simply wasn't implemented yet, which is exactly why the header's connection indicator used to cycle "Reconnecting" nonstop. `src/api/realtime/` is the implementation:

- **`websocket_routes.py`** — the one route, `GET /ws`. Deliberately **not** under `/api/v1` — it matches the frontend's `ApplicationEnvironment.wsBaseUrl` exactly (`ws://<host>/ws`).
- **`auth.py`** — a browser can't set a custom header on a WebSocket upgrade request, so the access token travels as `?token=<JWT>` instead (see the frontend's `buildSocketUrl()`). Validated through the same `AuthService.get_current_user()` every REST route already uses — no separate JWT-verification logic. An invalid/missing token closes the connection with code `4401` *before* ever calling `accept()`, the WebSocket equivalent of a 401.
- **`connection_manager.py`** — an in-memory registry of open connections and what each one is subscribed to (mirrors the frontend's own `SubscriptionManager`). `subscription_key(topic, channel)` matches the frontend's convention exactly (`topic:channel`, or bare `topic` with no channel).
- **`tick_serializer.py`** — converts a decoded Dhan feed packet (`TickerData`/`QuoteData`/`FullData`/`OIData`/`PrevCloseData`) into the `{security_id, last_price?, volume?, oi?, bid?, ask?}` shape the frontend's `RawMarketTick` expects. Only the fields a given packet variant actually carries are included — never fabricated.

**Wire protocol** (client ↔ server):
```
Client → server:  {"type": "subscribe" | "unsubscribe", "topic": "market", "channel"?: "NIFTY"}
Server → client:  {"category": "market" | "trade" | "order" | "risk" | "strategy" | "broker" | "system" | "notification",
                    "type": "tick" | ...,
                    "payload": <event-specific>}
```

**Heartbeat**: any message the server doesn't recognize as `subscribe`/`unsubscribe` (in practice, the frontend's own periodic `{"type":"ping"}`) gets an explicit `{"category":"system","type":"pong","payload":{}}` reply. This matters even when the market is closed or Dhan's feed isn't connected: the frontend's liveness check is "did *any* message arrive recently," not "did a tick specifically arrive" — without an explicit pong, an idle-but-perfectly-healthy connection would eventually look dead and get force-reconnected for no reason.

**Currently wired data source**: `MarketDataService.on_tick()` (see `api/dependencies/market_data.py`) broadcasts every parsed Dhan tick to every connection subscribed to the `market` topic — no channel-level filtering by instrument yet (the frontend currently subscribes to the bare `market` topic; per-instrument channels are a real extension point once a feature needs to narrow it). Real ticks only flow once `MarketDataService` is actually connected to Dhan's feed (`POST /api/v1/market/connect`, or the orchestrator's own startup) — the WebSocket connection itself, and heartbeat liveness, work independently of that.

Verify manually:
```bash
# 1. Get a token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username_or_email":"jdoe","password":"hunter22"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2. Connect with any WebSocket client, e.g. websocat or wscat:
websocat "ws://localhost:8000/ws?token=$TOKEN"
# then type: {"type":"subscribe","topic":"market"}
```

Tests: `tests/unit/test_connection_manager.py`, `tests/unit/test_tick_serializer.py`, `tests/integration/test_websocket_api.py`.

---

## Frontend Setup (native, without Docker)

If you'd rather run the frontend directly instead of via the Docker Compose stack above (the backend/database setup above still applies — the frontend needs a reachable backend on `http://localhost:8000`):

```bash
cd frontend

# 1. Install dependencies (first time, or after package.json changes)
npm install

# 2. Run the dev server
npm start
# equivalent to: ng serve
```

- **App:** http://localhost:4200
- Full architecture, conventions, and per-step documentation: `frontend/README.md`.

---

## Technology Stack

| Concern | Library | Version |
|---|---|---|
| Web framework | FastAPI | 0.115.x |
| ASGI server | Uvicorn | 0.35.x |
| Database ORM | SQLAlchemy (async) | 2.0.x |
| Database driver | asyncpg | 0.31.x |
| Migrations | Alembic | 1.18.x |
| Configuration | pydantic-settings | 2.10.x |
| Validation | Pydantic v2 | 2.11.x |
| Logging | Loguru | 0.7.x |
| Authentication | PyJWT + bcrypt | 2.7.x / 5.0.x |
| Testing | pytest + pytest-asyncio | 9.1.x / 1.4.x |

---

## Build Progress

| Step | Feature | Status |
|---|---|---|
| 1 | Backend foundation | ✅ Done |
| 2 | Database — PostgreSQL + SQLAlchemy + Alembic | ⏳ Pending |
| 3 | Dhan API client + Portfolio/Holdings/Orders/Funds endpoints | ✅ Done |
| — | Live Market Data (Dhan WebSocket feed) | ✅ Done |
| 5 | Historical Market Data module (`HistoricalDataService`, `GET /history`) | ✅ Done |
| 6 | Strategy Foundation (`Strategy` interface, `StrategyManager`, `DemoStrategy`) | ✅ Done |
| 7 | Technical Indicator Engine (`IndicatorService`: SMA/EMA/RSI/MACD/ATR/VWAP, `GET /indicator/*`) | ✅ Done |
| 8 | Market Data Engine (`CandleBuilder`: live ticks → completed OHLCV candles) | ✅ Done |
| 9 | Signal Engine (`SignalEngine` + `EMA_9_21_RSI_VWAP` strategy, `POST /signal/evaluate`) | ✅ Done |
| 10 | Broker Simulator (`IBroker` + `PaperBroker` + `TradingEngine`, `/broker/*`) | ✅ Done |
| 11 | Risk Management Engine (`IRiskManager` + `RiskManager` + 10 `RiskRule`s, `/risk/*`) | ✅ Done |
| 12.1 | Order Execution Engine (`OrderExecutionEngine` + `OrderMonitor`, retry-safe submission, state machine, notifies Trade Management via existing `reconcile()`, `/execution/*`) | ✅ Done |
| 10.9 | Risk Management Engine extension — Portfolio/Instrument/Margin/Exposure/Position/Session rules (+22), WAIT status, risk score, events, cache, `/risk/limits`, `/risk/history` — additive, zero breaking changes to Step 11 | ✅ Done |
| 12 | DhanBroker — live `IBroker` implementation, `TRADING_MODE=LIVE`, `/broker/live/*` | ✅ Done |
| 13 | Trade Management Engine (`TradeManagementEngine` + `TradeMonitor`, State Pattern, `/trade/*`) | ✅ Done |
| 13.1 | Trade Management Engine extension — event system (`TradeEvent`), Stop-Loss/Target Strategy Pattern (Fixed/Trailing/Breakeven, Single/Multiple/RiskReward/Percentage/TimeBased), multi-target ladder (`TARGET_1_HIT`/`TARGET_2_HIT`), distinct `TIME_EXIT`/`BROKER_EXIT`/`EMERGENCY_EXIT`, `emergency_exit()`, `archive_completed_trades()`, `update-stoploss`/`update-target`/`emergency-exit`/`archive` routes — additive, zero breaking changes to Step 13 | ✅ Done |
| 14 | PostgreSQL Persistence Layer (SQLAlchemy async + Alembic + Repository/UoW, `/db/*`, `/audit/*`, `*/history`) | ✅ Done |
| 14.1 | Trading Orchestrator (`TradingOrchestrator` — state machine, startup/shutdown sequencing, monitor coordination for all 5 existing Monitors, recovery via the previously-dead `RecoveryService`, session workflow derived from Market Context Engine, health aggregation, opt-in `DECISION_APPROVED → Risk → Execution` event routing, `/orchestrator/*`) — coordinator only, zero duplicated business logic | ✅ Done |
| 14.2 | Bug-fix pass (12 issues, all fixed) — broker auto-reconnect; `PositionModel` writer (`positions` table was permanently empty); Market Data → Candle Builder → Signal wiring (`LiveSignalRouter`, opt-in); `DecisionMonitor` (Signal → Decision, the 6th orchestrator-coordinated monitor, callback- not poll-driven); WebSocket access-token DEBUG log leak; several Trade Management Engine correctness fixes (target-ladder length cap, lock race, duplicate event, discrepancy false-positive, `is_recovery` false-positive, dead enum members) | ✅ Done |
| 10.5 | Instrument Selection Engine (`InstrumentSelectionEngine` + `DhanInstrumentProvider`, live NIFTY weekly option watchlist, `/instrument/*`) | ✅ Done |
| 10.6 | Market Scanner (`ScannerEngine` + 7-stage `ScannerPipeline` + `CandidateScorer`, ranked candidate output, `/scanner/*`) | ✅ Done |
| 10.7 | Market Context Engine (`MarketContextEngine` + 5 analyzers + `ContextScorer`, session/trend/volatility/momentum/health/expiry, `/context/*`) | ✅ Done |
| 10.8 | Decision Engine (`DecisionEngine` + 6-rule `DecisionPipeline` + `ConfidenceScorer`, APPROVED/REJECTED/WAIT/HOLD, `/decision/*`) | ✅ Done |
| 15 | Authentication & Authorization (`UserModel`/`User`/`Role`, bcrypt password hashing, JWT access tokens via `core/security.py`, `AuthService` — sole `UnitOfWork` user of `UserRepository`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `get_current_user` dependency, every existing router now gated at `include_router(..., dependencies=[Depends(get_current_user)])` in `app.py` with zero changes inside any protected route file, `scripts/create_user.py` seed script — no registration API, no refresh-token/MFA implementation yet by design; 40/40 tests passing, verified live against a real running server) | ✅ Done |
| — | Strategy engine | ⏳ Pending |
| — | Paper / live trading | ⏳ Pending |
| F1 | Frontend Step 1 — Angular 20 project foundation (standalone components, signals, strict TS, Bootstrap 5.3 + SCSS architecture, HTTP layer with 7-interceptor chain, global error handler, app shell with theming/sidebar/toast host, 17 shared components, no business screens) — see `frontend/README.md` | ✅ Done |
| F2 | Frontend Step 2 — Application layout (reusable app shell: header, sidebar with nested/collapsible nav + mobile off-canvas drawer, footer, route-driven breadcrumb, `PageContainer`; `@angular/animations` for toast enter/leave; theme system light/dark/auto with `prefers-reduced-motion`-guarded transitions; sidebar/theme state persisted via `localStorage`; keyboard/ARIA support; 87/87 tests passing) — see `frontend/README.md` | ✅ Done |
| F3 | Frontend Step 3 — Authentication & authorization foundation (`AuthService`/`TokenService`/`SessionService`/`UserContextService`/`AuthorizationService`, JWT bearer-token auth with session restore on startup, `authGuard`/`guestGuard`/`roleGuard`/`permissionGuard`, centralized 401 auto-logout + 403 toast, production-ready `LoginComponent`, working header `UserMenu` with logout — no business permissions; wired to the real backend's snake_case API as of Step 15 (see that row); 158/158 tests passing) — see `frontend/README.md` and `frontend/src/app/core/auth/README.md` | ✅ Done |
| F4 | Frontend Step 4 — Trading Dashboard (operational command-center at `/dashboard`, replacing the Step 1 placeholder; route-scoped `DashboardService` polling 12 backend endpoints in parallel with per-section failure isolation; 5 reusable card components + System Health/Recent Trades/Recent Orders/Recent Events/Quick Actions sections; real `Pause`/`Resume Trading` actions via `POST orchestrator/pause`/`resume`; 3 lazy-loaded ECharts widgets; configurable auto-refresh; light/dark + responsive; WebSocket-ready signal architecture, not yet implemented; 248/248 tests passing, verified live against the real backend) — see `frontend/README.md` and `frontend/src/app/features/dashboard/README.md` | ✅ Done |
| F5 | Frontend Step 5 — Real-time communication foundation (`RealtimeService` façade over `ConnectionManager`/`SubscriptionManager`/`EventRouter`; single shared WebSocket connection, auto-connected/disconnected on auth state; 8-state connection lifecycle with a two-stage `recovering → connected` handshake; exponential-backoff reconnect + format-agnostic heartbeat + connection-health signal; reference-counted topic/channel subscriptions with automatic resubscribe-after-reconnect; centralized, category-based event routing that never lets a malformed message reach a consumer; notification-count foundation only, no notification center; 3 infrastructure components (`ConnectionStatusIndicator`/`ReconnectButton`/`RealtimeHealthBadge`), no business widgets; no backend WS endpoint exists yet — genuinely connects, fails, and retries against today's backend without crashing, verified live; 313/313 tests passing) — see `frontend/README.md` and `frontend/src/app/core/realtime/README.md` | ✅ Done |
| F6 | Frontend Step 6 — Market Watch (primary instrument/quote source for future modules at `/market/watch`, replacing the nav sidebar's disabled placeholder; route-scoped `MarketWatchService` merging `GET instrument/watchlist` + `GET scanner/candidates` by `security_id`, polling on a timer plus a genuine `RealtimeService.on('market')` subscription that receives nothing yet — no backend feed exists; root-provided `WatchlistService` for client-side, `localStorage`-persisted watchlists/favorites/recently-viewed/recent-searches, since no backend watchlist-persistence endpoint exists; client-side debounced search/filter, since no backend search endpoint exists; three-panel layout (watchlists/search/favorites — instrument table — selected-instrument detail); fields the backend doesn't provide (OHLC, prev close, 52-week high/low, change%) always render "—", never fabricated; instrument universe scoped to one underlying's option chain, not a general equity catalogue — see the feature README's "Known data gaps"; 9 feature components, no business/trading logic; 407/407 tests passing, verified live against a mocked backend) — see `frontend/README.md` and `frontend/src/app/features/market-watch/README.md` | ✅ Done |
