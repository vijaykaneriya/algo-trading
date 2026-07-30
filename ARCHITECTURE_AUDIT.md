# Trading Platform — Architecture Audit

**Audit date:** 2026-07-19
**Auditor role:** Principal Software Architect (independent review)
**Method:** Direct source-code inspection (file tree, grep-based cross-reference of every callback/wiring point, `openapi()` schema dump for the API inventory, full reads of every domain/service/infrastructure file touching a reported claim). No claim in this document is based on the step-by-step build history alone — every wiring claim (what calls what, what's actually started, what's actually persisted) was independently re-verified by grepping for real call sites, not inferred from docstrings.
**Ground rule:** If something cannot be verified in the code, this document says so explicitly — `Not Found in Current Codebase` — rather than guessing.

---

## 1. Executive Summary

### Project purpose

A personal, single-operator algorithmic options-trading platform for NSE (specifically NIFTY index weekly options today), built as a FastAPI backend. It integrates with the Dhan broker (REST + WebSocket) for market data and order execution, and is organized as a chain of independently-testable "engines" — instrument selection, market scanning, market context/regime detection, decision-making, risk management, trade management — intended to eventually compose into an automated pipeline from live tick to executed, risk-checked, managed trade.

### Current maturity

**Advanced prototype / integration-incomplete.** Every individual engine in the chain is genuinely, substantially implemented — not stubbed — with real Dhan API integration (verified against the live account throughout development), real async I/O, and unusually thorough inline design-rationale documentation. However, the engines are **not wired together into an automatic pipeline**. Every engine is independently reachable and testable via its own REST endpoints, but nothing in the running application connects `Signal → Decision → Risk → Trade Execution` automatically. This is the single most important fact about the codebase's current state (see §7, §17, §21).

### Overall architecture quality

High, with a real and consistent architectural discipline: Clean Architecture layering (domain → interfaces → services → infrastructure → API) is followed with unusual rigor for a project this size, the Strategy/Pipeline/Repository/Observer patterns are used correctly and consistently (not just present but idiomatically applied — see §18), and Dependency Inversion is enforced even where the codebase's own instruction set explicitly forbade modifying an "upstream" module (via `typing.Protocol` structural interfaces — see §4, §18). The configuration surface is exceptionally thorough — nothing observed is hardcoded where the codebase's own conventions call for a config value.

### Major strengths

- Consistent Clean Architecture across all ~20 engines/modules built to date, not just the earliest ones.
- Extensive, genuine Dependency Inversion: every cross-engine dependency on a "frozen" module goes through an ABC or a `Protocol`, never a concrete import, so later engines never modify earlier ones.
- Config-driven everywhere: ~180 environment-variable-backed settings, no discovered hardcoded business thresholds.
- Real external-system verification: Dhan REST and WebSocket integration was tested against a live account, not mocked, at multiple points in the build history (documented directly in commit-equivalent docstrings).
- Event-driven design used consistently in every engine from the Instrument Selection Engine onward (`on_event()` + typed event enums).
- Repository + Unit-of-Work pattern correctly implemented for the persistence layer (9 repositories, 13 ORM models, one transactional boundary).

### Major weaknesses

- **No end-to-end orchestration.** `TradingEngine.on_signal()` has zero callers anywhere in the codebase. `SignalEngine.on_signal()`/every engine's `on_event()` callback registries have zero external listeners. Every background `Monitor` class (`InstrumentMonitor`, `ScannerMonitor`, `ContextMonitor`, `TradeMonitor`) is constructed but never `.start()`ed. The system currently only does anything when an operator (or a script) manually calls a REST endpoint.
- **No authentication or authorization anywhere.** Confirmed via full-codebase grep: no `OAuth`, `APIKeyHeader`, `HTTPBearer`, or any auth dependency exists on any of the 83 routes. Every endpoint — including ones that mutate trading configuration and (in `broker_live.py`) place real orders — is unauthenticated.
- **No automated test suite.** `backend/tests/` exists but contains only empty `__init__.py` files. `pytest` is not even in `requirements.txt`. All verification during development was ad hoc, interactive Python run once and discarded, never committed as regression tests.
- **`RecoveryService` is dead code that contradicts its own docstring.** Its docstring states "Called once at startup (see `api/dependencies/database.py`)" — grep confirms it is never instantiated anywhere, including in that file.
- **Partial persistence.** Of `PersistenceService`'s six `record_*()` methods, only `record_signal`, `record_managed_trade`, and `record_risk_event` are ever called by any route. `record_order`, `record_trade`, and `record_wallet_snapshot` are fully implemented and never invoked — orders and broker-level trades placed via `/broker/*` are not persisted.
- **No containerization, no CI/CD, no git repository.** `git status` at the repo root returns "not a git repository." No `Dockerfile`, `docker-compose.yml`, or `.github/workflows` exist anywhere in the tree.
- **Two parallel, only-partially-reconciled risk concepts**: `RiskConfig` (`services/risk_config.py`, used by `TradingEngine`/`PaperBroker`) and `RiskManagerConfig`/`RiskManager` (the actual rule-pipeline engine) overlap in field names (`max_daily_loss`, `max_risk_per_trade_percent`) but are two independent objects, populated from two independent sets of `Settings` fields, with no shared source of truth.
- **No frontend.** `frontend/` exists as an empty directory.
- **Sandbox cannot reach PostgreSQL.** Every `/*/validate`, `/*/evaluate`, `/*/history` call that touches `PersistenceService` fails at the database connection step in this environment (confirmed directly during Step 10.9 testing: `ConnectionRefusedError: [Errno 111] Connect call failed ('127.0.0.1', 5432)`). This is an environment fact, not a code defect, but it means the persistence layer has never been exercised end-to-end against a real Postgres instance in this environment — only against a documented SQLite substitution during Step 14's own testing.

### Technical debt

Concentrated in exactly one place: the missing orchestration layer between Decision Engine, Risk Management Engine, and order execution. Every individual engine is low-debt (consistent patterns, thorough docstrings, additive-only extension history). The debt is architectural-completeness debt, not code-quality debt.

### Architecture score: 78 / 100

Strong, consistent internal architecture (would score higher — mid-to-high 80s — as a components library); marked down for the absence of the orchestration layer that is the actual point of a trading platform, the two-risk-config duplication, and zero test coverage, all of which are structural, not cosmetic.

### Production readiness score: 22 / 100

Not production-ready and not close: no authentication on any endpoint (including live-order-placing ones), no tests, no CI/CD, no containerization, no monitoring/alerting, no secrets management beyond a `.env` file, and — most fundamentally — no automated trading loop exists to put into production. See §25 for the full breakdown.

---

## 2. Technology Stack

| Concern | Value | Verified from |
|---|---|---|
| Programming Language | Python | `backend/src/**/*.py` (241 files) |
| Python Version (declared) | **Not Found in Current Codebase.** No `pyproject.toml`, `setup.py`, `setup.cfg`, or `python_requires` declaration exists anywhere in the tree. Every step's own instructions specified "Python 3.13," but this is never formally pinned. | `find` for `pyproject.toml`/`setup.py`/`setup.cfg` — none exist |
| Python Version (actual interpreter) | 3.12.3 (system Python; `backend/.venv/bin/python3.12` is a symlink to `/usr/bin/python3`) | Direct interpreter check |
| Web Framework | FastAPI 0.115.14 | `requirements.txt` |
| ASGI Server | Uvicorn 0.35.0 (`[standard]` extras) | `requirements.txt` |
| Validation / Settings | Pydantic 2.11.7, pydantic-settings 2.10.1 | `requirements.txt` |
| HTTP Client | httpx 0.28.1 (Dhan REST calls) | `requirements.txt` |
| WebSocket Client | websockets 16.1 (Dhan Live Market Feed) | `requirements.txt` |
| Logging | Loguru 0.7.3, with a `logging.Handler` interceptor redirecting stdlib `logging` (uvicorn, SQLAlchemy) into it | `requirements.txt`, `core/logging.py` |
| Environment loading | python-dotenv 1.1.1 (via `pydantic-settings`' `SettingsConfigDict(env_file=".env")`) | `requirements.txt`, `core/config.py` |
| Database | PostgreSQL (target/production), driver `asyncpg` 0.31.0 | `requirements.txt`, `core/config.py` (`database_url` default is a `postgresql+asyncpg://` URL) |
| Database (sandbox substitute) | SQLite (`aiosqlite`), used only during Step 14's own ad hoc verification — not present in `requirements.txt`, not the default `DATABASE_URL` | Prior session's own disclosed testing notes; not installed as a formal dependency |
| ORM | SQLAlchemy 2.0.51 (async, `Mapped`/`mapped_column` 2.x style throughout) | `requirements.txt`, `infrastructure/database/models/*.py` |
| Migrations | Alembic 1.18.5 (one migration present: `8f96a24e6740_initial_schema.py`) | `requirements.txt`, `backend/alembic/versions/` |
| WebSocket (server-side, e.g. for a future dashboard push) | **Not Found in Current Codebase.** FastAPI's own WebSocket routes are never used — the `websockets` dependency is exclusively an outbound client to Dhan. | grep for `@app.websocket` / `WebSocketRoute` — none found |
| Broker Integration | Dhan (dhanhq.co) — REST v2 API + Live Market Feed binary WebSocket protocol, hand-rolled (no official Dhan Python SDK dependency) | `infrastructure/dhan/*` |
| Task Scheduler | **Not Found in Current Codebase.** No Celery, APScheduler, cron integration, or any scheduler library. The four `*Monitor` classes are hand-rolled `asyncio.create_task` loops, and none of them are ever started (see §17). | `requirements.txt` (absent), grep for scheduler libraries |
| Dependency Injection | FastAPI's own `Depends()` system exclusively — no `dependency_injector`, `punq`, or similar DI framework. Stateful singletons are plain module-level globals in `api/dependencies/*.py`, captured once at import time. | Every `api/dependencies/*.py` file |
| Configuration System | `pydantic_settings.BaseSettings` (one class, `Settings`, ~180 fields, `core/config.py`), `.env`-file-backed | `core/config.py` |
| Testing Framework | **Not Found in Current Codebase.** `pytest` is not in `requirements.txt`; `backend/tests/{unit,integration}/` contain only empty `__init__.py`. | `requirements.txt`, `find backend/tests` |
| Logging Framework | Loguru (see above) | — |
| Caching | No external cache (no Redis, no Memcached). Every "*Cache" class (`InstrumentCache`, `ScannerCache`, `ContextCache`, `DecisionCache`, `RiskCache`) is a hand-rolled in-process TTL dict/deque — lost on restart, not shared across processes. | grep for `redis`/`memcache` in `requirements.txt` — none; direct reads of every `*_cache.py` file |
| Package Manager | pip + `requirements.txt` (no Poetry, no `uv`, no lockfile) | `backend/requirements.txt` |
| Containerization | **Not Found in Current Codebase.** No `Dockerfile`, `docker-compose.yml`, or `.dockerignore` anywhere. | `find` across the whole repo |
| Deployment | **Not Found in Current Codebase.** No `.github/workflows`, no `Procfile`, no deployment scripts beyond `backend/scripts/setup.sh` (a local dev-environment bootstrap script, not a deployment pipeline). | `find`, `cat backend/scripts/setup.sh` |
| Version Control | **Not a git repository.** `git status` at the repo root returns `fatal: not a git repository`. | Direct check |
| Frontend | **Empty.** `frontend/` exists as a directory with zero files. README and `.env.example` both reference an eventual Angular app (`CORS_ORIGINS=http://localhost:4200`) but no Angular project, `package.json`, or any frontend code exists. | `ls frontend/`, `.env.example` |

---

## 3. Folder Structure

```
dhan-latest/
├── README.md                      # Living build log — architecture tree + step-by-step progress table
├── frontend/                      # EMPTY — no files
└── backend/
    ├── main.py                    # Uvicorn entry point (imports src.api.app:create_app)
    ├── requirements.txt           # pip dependencies, pinned exact versions
    ├── alembic.ini, alembic/      # Async migrations (env.py targets Base.metadata)
    ├── .env / .env.example        # Local secrets / safe template
    ├── backups/                   # DatabaseAdminService's pg_dump output target (empty in this sandbox)
    ├── scripts/setup.sh           # Local dev bootstrap (venv + pip install) — not a deployment script
    ├── tests/                     # unit/ and integration/ dirs, each containing only an empty __init__.py
    └── src/
        ├── api/
        │   ├── app.py              # FastAPI factory: CORS, global AppError handler, /health, lifespan, 16 router registrations
        │   ├── dependencies/       # One file per engine: module-level singleton construction + FastAPI Depends() providers (16 files)
        │   └── v1/
        │       ├── routes/         # 16 route files, 83 distinct paths / 89 operations (see §8)
        │       └── schemas/        # Pydantic request/response models, one file per route module
        │
        ├── core/
        │   ├── config.py           # Settings(BaseSettings) — ~180 fields, single source of truth
        │   ├── logging.py          # Loguru setup + stdlib-logging interception
        │   └── exceptions.py       # AppError base + NotFoundError, ValidationError
        │
        ├── domain/
        │   ├── entities/           # 33 files — pure dataclasses/enums, zero framework imports
        │   └── interfaces/         # 15 files — ABCs (IBroker, IRiskManager, RiskRule, DecisionRule, ScannerFilter, Strategy, SignalEvaluator, TradeState, IndicatorCalculator, HistoricalDataRepository, InstrumentProvider) and typing.Protocols (WatchlistSource, ExpirySource, MarketContextProvider, CandidateSource)
        │
        ├── services/                # 60 files — the application/use-case layer (see §5 for the full inventory)
        │   ├── strategies/          # Strategy plugins (DemoStrategy)
        │   ├── indicators/          # SMA/EMA/RSI/MACD/ATR/VWAP calculators
        │   ├── signal_evaluators/   # EMA_9_21_RSI_VWAP
        │   ├── brokers/             # PaperBroker, DhanBroker
        │   ├── risk_rules/          # 10 Step-11 rules + 22 Step-10.9 rules across 7 files
        │   ├── decision_rules/      # 6 DecisionRule plugins
        │   ├── scanner_filters/     # 7 ScannerFilter pipeline stages
        │   └── (57 top-level service files — engines, caches, scorers, publishers, monitors, configs)
        │
        └── infrastructure/
            ├── database/
            │   ├── base.py          # Declarative Base + UUID/Timestamp/SoftDelete mixins
            │   ├── engine.py        # create_async_engine / async_sessionmaker factory functions
            │   ├── unit_of_work.py  # UnitOfWork — one transaction, 9 repositories attached
            │   └── models/          # 13 ORM models across account.py, audit.py, config.py, trading.py
            ├── dhan/
            │   ├── client.py, config.py, exceptions.py     # HTTP client (httpx), auth headers, typed exceptions
            │   ├── historical_data_repository.py            # HistoricalDataRepository implementation
            │   ├── instrument_provider.py                   # InstrumentProvider implementation
            │   └── market_feed/     # models.py (binary packet structs), parser.py, tick_adapter.py
            └── repositories/        # 9 repository classes, one per aggregate (trade, order, position, wallet, signal, strategy, risk, configuration, audit)
```

**Responsibility of every major folder:**

- **`domain/entities/`** — pure business data. No Pydantic, no SQLAlchemy, no FastAPI import anywhere in this folder (spot-checked across `risk.py`, `candle.py`, `position.py`, `decision.py`, `context_snapshot.py`). This is the innermost Clean Architecture ring.
- **`domain/interfaces/`** — the contracts everything else depends on instead of concrete classes. Mixes true ABCs (for classes this codebase itself implements, e.g. `IBroker`) with `typing.Protocol`s (for structural conformance to a *frozen* class the current step is forbidden from modifying, e.g. `WatchlistSource` conforms `InstrumentSelectionEngine` without it declaring any inheritance).
- **`services/`** — the application/use-case layer: every engine's orchestration logic, every pluggable rule/filter/analyzer, every cache/scorer/publisher. This is where nearly all business logic lives.
- **`infrastructure/`** — everything that talks to the outside world: Postgres (via SQLAlchemy), Dhan's REST API (via httpx), Dhan's WebSocket feed (via `websockets`, hand-parsed binary protocol).
- **`api/`** — the outermost ring: FastAPI-specific request/response translation only. Route handlers are consistently thin — they compose data from a Dep-injected engine and a schema's `from_domain()`, with business logic pushed down into `services/`.

---

## 4. Clean Architecture

| Layer | Present? | Location | Notes |
|---|---|---|---|
| Presentation Layer | Yes | `api/v1/routes/*.py` | Thin; every route handler observed delegates to a service/engine and a schema `from_domain()` classmethod. No business logic found inline in a route beyond request-composition (e.g. `routes/risk.py` assembling a `RiskContext` from multiple broker calls — arguably *this* is a Clean Architecture violation, see below). |
| Application / Service Layer | Yes | `services/*.py` | The largest layer (60 files). Engines, pipelines, rules, scorers, caches, publishers, monitors. |
| Domain Layer | Yes | `domain/entities/`, `domain/interfaces/` | Correctly framework-free. Verified no `import fastapi` / `import sqlalchemy` / `import pydantic` anywhere under `domain/`. |
| Infrastructure Layer | Yes | `infrastructure/database/`, `infrastructure/dhan/` | Correctly isolated — domain and most services never import `infrastructure/dhan` directly; instead they depend on `domain/interfaces/instrument_provider.py`, `historical_data_repository.py`, etc. |
| Repository Layer | Yes | `infrastructure/repositories/*.py` | 9 repositories, each wrapping one ORM model family; only reached through `UnitOfWork`. |
| Event Layer | Yes (partial — see §10) | `domain/entities/*_event.py` (7 files: `instrument_event`, `scanner_event`, `context_event`, `decision_event`, `risk_event`, plus `MarketDataService`'s tick/connect callbacks and `CandleBuilder`'s candle-complete callback) | Every engine publishes typed events through an `on_event()` registry. **No engine's events are consumed by any other engine** — see §10 for the full audit of who publishes vs. who (if anyone) subscribes. |
| Configuration Layer | Yes | `core/config.py` (`Settings`) + one `*Configuration`/`*Config` dataclass per engine | Two-tier: `Settings` reads the environment once; each engine gets its own typed, mutable config object built from a `Settings` slice, exposed for runtime mutation via `POST /*/config`. |
| Dependency Injection | Yes | `api/dependencies/*.py` | FastAPI's native `Depends()`, not a DI framework. Stateful engines are module-level singletons (built once at import time); stateless/cheap-to-build things are request-scoped via `Depends(get_x)` functions. |

### Is Clean Architecture correctly implemented?

**Yes, with unusually high fidelity for a codebase this size — and one recurring, deliberate exception worth naming precisely.**

The dependency rule (outer layers depend on inner layers, never the reverse) holds up under inspection:
- `domain/entities/*.py` — zero framework imports, confirmed by spot-check.
- `services/*.py` — depend on `domain/`, never on `infrastructure/` or `api/` directly, **with one class of engineered exception**: newer engines that must read a *frozen* sibling engine's live state (e.g. `DecisionEngine` reading `MarketScanner`'s candidates, `MarketContextEngine`'s snapshot, and `IBroker`'s positions) do so through `typing.Protocol`s defined in `domain/interfaces/`, not through direct imports of the concrete engine class. This is Dependency Inversion applied retroactively onto classes that predate the interface and were never allowed to be modified to declare it — a genuinely clever, consistent technique used across at least four engines (`WatchlistSource`, `ExpirySource`, `MarketContextProvider`, `CandidateSource`).
- `infrastructure/*.py` — implements `domain/interfaces/*` (e.g. `DhanHistoricalDataRepository(HistoricalDataRepository)`), never the reverse.
- `api/*.py` — the only layer permitted to import concrete infrastructure (e.g. `api/dependencies/risk.py` constructing `RiskManager` directly) — correct, since dependency injection composition roots are expected to know concrete types.

**The one consistent violation:** route handlers in several modules (most visibly `routes/risk.py`, `routes/context.py`'s callers, and by design every `/*/validate` and `/*/evaluate` endpoint) perform non-trivial **business computation** — not just translation — before calling into the engine: `routes/risk.py::validate_trade` computes exposure aggregation, consecutive win/loss streaks, and a day-scoped peak-equity tracker (`_update_daily_peak`, module-level mutable state) directly in the route file. This is meaningful domain logic living in the Presentation layer, which a strict Clean Architecture reading would push into a service. It is a deliberate, explicitly-documented trade-off in the codebase's own comments (framed as "the caller assembles the context, `RiskManager` stays pure") rather than an oversight, but it is still a layering compromise worth naming, and it is the same pattern repeated in `routes/scanner.py` (adapter binding) and `routes/decision.py` (request-to-domain-object mapping) to a lesser degree.

---
