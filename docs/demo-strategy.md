# Demo Strategy — Full Reference

This document explains everything about the `Demo` strategy currently shipped in the backend: what it is, every parameter it exposes, how its logic works, how it is (and isn't) executed, and exactly what has to be true before it could ever actually place a trade.

**TL;DR up front:** `DemoStrategy` is a reference/scaffolding implementation, not a real trading strategy. It always returns `HOLD` and is not wired into the live candle → signal → decision → risk → execution pipeline. It exists to prove the Strategy plugin architecture and its CRUD/lifecycle REST API work end-to-end — it will never place a trade as the code stands today.

---

## 1. What it is

- **Class:** `DemoStrategy` in `backend/src/services/strategies/demo_strategy.py`
- **Identity string (`name`):** `"Demo"` — this is the value used everywhere: the DB row name, the `{name}` path parameter on every strategy REST route, and the strategy field in WebSocket broadcasts.
- **Purpose (from its own docstring):** *"proves the plugin architecture works end-to-end with zero real trading logic. Always returns HOLD, regardless of candle data."* It is an explicit template — the codebase's own comments say EMA / RSI / MACD / VWAP / SuperTrend / Breakout strategies are "separate, later steps" that will live alongside this file and register the same way. None of those exist yet — `DemoStrategy` is the **only** concrete `Strategy` implementation in the repo today.

### Full source

```python
"""
services/strategies/demo_strategy.py

DemoStrategy — proves the plugin architecture works end-to-end with zero
real trading logic. Always returns HOLD, regardless of candle data.

This is intentionally the simplest possible Strategy implementation: a
template for the shape every future strategy will follow, with no
indicator math. EMA / RSI / MACD / VWAP / SuperTrend / Breakout strategies
are separate, later steps — each will live next to this file as its own
class and register the same way.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import Signal, SignalType
from src.domain.interfaces.strategy import Strategy


class DemoStrategy(Strategy):
    """Always-HOLD strategy used to verify StrategyManager wiring."""

    def __init__(self, symbol: str = "DEMO", timeframe: CandleInterval = CandleInterval.ONE_MINUTE) -> None:
        self._symbol = symbol
        self._timeframe = timeframe
        self._candles_seen = 0

    @property
    def name(self) -> str:
        return "Demo"

    def initialize(self) -> None:
        self._candles_seen = 0

    def on_new_candle(self, candle: Candle) -> Signal:
        self._candles_seen += 1
        return Signal(
            signal_type=SignalType.HOLD,
            symbol=self._symbol,
            timeframe=self._timeframe,
            timestamp=candle.timestamp,
            reason=[f"DemoStrategy always holds (candle #{self._candles_seen})"],
        )

    def reset(self) -> None:
        self._candles_seen = 0
```

It implements the generic `Strategy` ABC (`backend/src/domain/interfaces/strategy.py`), which every future strategy will also implement:

```python
class Strategy(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def initialize(self) -> None: ...

    @abstractmethod
    def on_new_candle(self, candle: Candle) -> Signal: ...

    @abstractmethod
    def reset(self) -> None: ...
```

---

## 2. Strategy logic, in detail

There is no trading logic. Concretely:

- **Signals/indicators used:** none. No EMA, RSI, MACD, VWAP, SuperTrend, or breakout math anywhere in the class.
- **Entry conditions:** none. `SignalType` has three legal values (`BUY_CALL`, `BUY_PUT`, `HOLD`) and `DemoStrategy.on_new_candle()` only ever returns `HOLD`.
- **Exit conditions:** none — since it never opens a position, there's nothing to exit. (Strategies in this architecture are pure decision functions anyway; they don't place orders themselves.)
- **Position sizing:** not a strategy concern in this codebase — order quantity is a Trading Orchestrator setting (`orchestrator_default_order_quantity`), not something any strategy computes.
- **Risk management:** none inside the class itself.
- **Instruments/timeframes:** it stamps every emitted `Signal` with a hardcoded placeholder `symbol` (default `"DEMO"`) and `timeframe` (default `CandleInterval.ONE_MINUTE`) from its constructor — it does **not** derive these from the incoming `Candle` (the `Candle` entity itself doesn't even carry a symbol field, only OHLCV + timestamp). Whatever candle it's handed, the emitted signal's `symbol`/`timeframe` stay whatever was passed at construction time.
- **Internal state:** a single counter, `_candles_seen`, incremented on every `on_new_candle()` call and reset to `0` by `initialize()`/`reset()`. It's used only to number the human-readable `reason` string (e.g. `"DemoStrategy always holds (candle #7)"`) — it has no effect on the returned signal type.

In the running app it is constructed with **no arguments** (`backend/src/api/dependencies/strategy.py`), so in practice `symbol` is always `"DEMO"` and `timeframe` is always `"1m"` — these are not currently configurable from the API, Settings, or database.

---

## 3. Every parameter, exactly

There are two distinct layers of "parameters" here — don't confuse them:

### A. Constructor arguments (code-only, not exposed via any API)

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `symbol` | `str` | `"DEMO"` | Placeholder symbol stamped onto every emitted `Signal`. Not a real tradable instrument. Never overridden anywhere in the codebase. |
| `timeframe` | `CandleInterval` | `ONE_MINUTE` (`"1m"`) | Placeholder timeframe stamped onto every emitted `Signal`. Does **not** filter which candles reach `on_new_candle` — it's metadata only. |

These can only be changed by editing `backend/src/api/dependencies/strategy.py` and redeploying — there's no runtime or config-file way to change them today.

### B. `StrategyConfig` — the operator-tunable config (generic to any strategy)

This is the config exposed through the REST API and persisted per-strategy in the database as a JSON blob. It's generic scaffolding for *all* strategies, not specific to `DemoStrategy`'s internals.

File: `backend/src/domain/entities/strategy_config.py`

```python
@dataclass
class StrategyConfig:
    priority: int = 0
    max_positions: int = 1
    max_trades_per_day: int = 5
    trading_session: str = "ANY"
    risk_profile: str = "STANDARD"
    cooldown_seconds: int = 300
    execution_mode: str = "PAPER"
```

| Field | Type | Default | What it's meant to do | Enforced today? |
|---|---|---|---|---|
| `priority` | `int` | `0` | Rank this strategy among others when multiple compete. Must be `>= 0`. | **No** — nothing reads it to sequence execution. |
| `max_positions` | `int` | `1` | Cap on concurrent open positions for this strategy. Must be `>= 1`. | **No** — no code path checks it before allowing a trade. |
| `max_trades_per_day` | `int` | `5` | Daily trade cap. Must be `>= 1`. | **No.** |
| `trading_session` | `str` | `"ANY"` | Intended session gate (e.g. restrict to a market session). Free-form string, no validation of allowed values. | **No** — no session-gating signal exists yet. |
| `risk_profile` | `str` | `"STANDARD"` | Free-form label. | **No** — not consumed by RiskManager or anything else. |
| `cooldown_seconds` | `int` | `300` | Minimum gap between trades. Must be `>= 0`. | **No.** |
| `execution_mode` | `str` | `"PAPER"` | Presumably `"PAPER"` vs `"LIVE"`. Free-form string. | **No** — OrderExecutionEngine doesn't read it. |

**Every one of these fields is stored and independently PATCH-able, but currently inert** — they are placeholders for risk/scheduling logic that hasn't been built yet, not live controls.

`StrategyConfig.from_dict()` / `.to_dict()` tolerate unknown/missing keys (ignore/default-fill), so old config blobs stay loadable across schema changes.

### C. `core/config.py` Settings — where the defaults above come from

`backend/src/core/config.py` (~line 322), under `Settings(BaseSettings)`, `.env`-backed:

```python
strategy_default_priority: int = 0
strategy_default_max_positions: int = 1
strategy_default_max_trades_per_day: int = 5
strategy_default_trading_session: str = "ANY"
strategy_default_risk_profile: str = "STANDARD"
strategy_default_cooldown_seconds: int = 300
strategy_default_execution_mode: str = "PAPER"
```

These seed the `StrategyConfig` written to the database the first time a strategy (i.e. `"Demo"`, the only one that exists) is reconciled. Change these in `.env` to change the default config new strategies start with.

**There is no Settings field that selects which strategy runs**, no `strategy_demo_symbol`/`strategy_demo_timeframe`, and no enable/disable-by-default flag — `DemoStrategy` is unconditionally registered in code, not gated by environment.

For context, the adjacent orchestrator-level settings that would matter if a strategy's signal ever needed to reach an order (see §5):

```python
orchestrator_auto_start: bool = False
orchestrator_auto_route_decisions: bool = False
orchestrator_default_order_quantity: int = 1        # placeholder — no position-sizing engine exists yet
orchestrator_default_stop_loss_percent: float = 20.0
```

### D. ORM row (`StrategyModel`) — identity/metadata, separate from the config blob

`backend/src/infrastructure/database/models/trading.py`:

| Column | Type / default |
|---|---|
| `name` | unique, indexed string (`"Demo"`) |
| `config` | JSON dict — the `StrategyConfig.to_dict()` blob from §B |
| `is_active` | bool, default `True`, kept in sync with `status != DISABLED` |
| `description` | nullable string(500) |
| `category` | string(50), default `"general"` |
| `version` | string(20), default `"1.0.0"` |
| `owner` | nullable string(100) |
| `status` | string(20), default `"INITIALIZING"` (a `StrategyStatus` enum value) |

---

## 4. How it gets executed / triggered

### Registration (app startup)

`backend/src/api/dependencies/strategy.py` registers it unconditionally as a module-level singleton, same pattern as every other engine:

```python
_manager = StrategyManager()
_manager.register(DemoStrategy())
_registry_service = StrategyRegistryService(_manager, get_persistence_service(), _default_config)
```

One `DemoStrategy` instance exists for the entire app lifetime.

### Is it wired into the Scanner / Decision Engine / Trading Orchestrator? **No.**

This is the single most important thing to understand: `StrategyManager.on_new_candle()` — the only method that actually invokes `DemoStrategy.on_new_candle()` — is **never called anywhere in production code**. Nothing feeds it live candles. Specifically:

- `TradingOrchestrator`'s event wiring (`_subscribe_events`, `_on_decision_event`, `_route_decision_to_risk`, `_route_risk_to_execution`) connects `DecisionEngine → RiskManager → OrderExecutionEngine` directly — it never touches `StrategyManager` or `DemoStrategy`.
- The `strategy_name` string that flows through `DecisionResult` / `TradeRequest` / `OrderRequest` comes from whatever the *caller* of `DecisionEngine.evaluate()` passes in as `request.strategy_name` — it is not produced by `StrategyManager` or `DemoStrategy`.
- No candle-builder or market-scanner code path calls into `StrategyManager`.

This matches `ARCHITECTURE_AUDIT.md`'s top-level finding: *"the engines are not wired together into an automatic pipeline... nothing in the running application connects Signal → Decision → Risk → Trade Execution automatically."* That statement is independently verified true specifically for `DemoStrategy` — it's fully controllable via REST (see below) but structurally disconnected from anything that could make it actually run against real data.

### What you actually get: a CRUD/lifecycle API, not a "run" button

There is **no endpoint that starts signal generation**. All routes are mounted at `/api/v1/strategies` (auth-protected, `backend/src/api/v1/routes/strategy.py`):

| Method & path | What it does |
|---|---|
| `GET /strategies` | List all registered strategies (reconciles the in-process registry against DB rows) |
| `GET /strategies/{name}` | One strategy's detail — status, health, config |
| `GET /strategies/{name}/config` | Get its `StrategyConfig` |
| `PATCH /strategies/{name}/config` | Update config fields (only fields you send are changed); broadcasts a `strategy`/`config_updated` WebSocket event |
| `POST /strategies/{name}/enable` | `INITIALIZING`/`DISABLED`/`PAUSED` → `RUNNING` |
| `POST /strategies/{name}/disable` | any state → `DISABLED` |
| `POST /strategies/{name}/pause` | `RUNNING`/`WAITING` → `PAUSED` |
| `POST /strategies/{name}/resume` | `PAUSED` → `RUNNING` |
| `GET /strategies/{name}/statistics` | Trade/signal stats from persisted history |
| `GET /strategies/{name}/signals` | Recent signals for this strategy |
| `GET /strategies/signals/recent` | Most recent signals across all strategies |

**Enable/disable/pause/resume only flip the `status` column in the database** and broadcast a WebSocket event — they do not start or stop any candle feed, because no such feed exists. Calling `POST /strategies/Demo/enable` sets its DB status to `RUNNING` and its computed health to `HEALTHY` (since the in-process instance is always registered), but this has **zero effect** on any actual trade or signal being generated — nothing will call `on_new_candle()` as a result.

`GET /strategies/Demo/signals` and `GET /strategies/signals/recent` will stay empty for `"Demo"` indefinitely under current wiring, because nothing ever writes a signal row for it in production.

### Preconditions for it to ever actually produce a trade

None of these are reachable today, because step zero — something calling `StrategyManager.on_new_candle()` — doesn't exist. But if that gap were closed, here is everything that would additionally have to be true, per the existing orchestrator code:

1. `TradingOrchestrator` state machine must be `RUNNING` (it does not auto-start unless `orchestrator_auto_start=True` in `.env`, default `False` — otherwise start it manually via `/api/v1/orchestrator/*`).
2. `orchestrator_auto_route_decisions` must be `True` (default `False`) for approved decisions to auto-flow to Risk → Execution.
3. Trading must be enabled and the current session must allow new entries (market-hours/session gating).
4. `MarketDataService` must be connected to Dhan (`POST /api/v1/market/connect`) so real ticks/candles exist at all.
5. `RiskManager.validate()` must approve the resulting trade request.

And even then — since `DemoStrategy` only ever emits `HOLD` — it would still never itself cause a trade. It is architecturally incapable of doing so by design; that's the point of it.

---

## 5. Tests

`backend/tests/unit/test_strategy_registry_service.py` is the only test file covering this feature. It doesn't import `DemoStrategy` directly — it defines a local `_AlwaysHold(Strategy)` fixture that behaves identically, and drives it through a fresh `StrategyManager`/`StrategyRegistryService` per test. Coverage includes:

- Registering a strategy creates a DB row (`status=INITIALIZING`, `is_registered=True`, default config).
- Health computation: `DISABLED` → `OFFLINE`; `PAUSED` → `WARNING`; `RUNNING` + registered → `HEALTHY`; `RUNNING` but **not** in-process-registered (a "ghost" DB row) → `ERROR`.
- Status transitions: enable → pause (requires `RUNNING`) → resume (requires `PAUSED`) → disable; acting on an unknown strategy name raises `KeyError`.
- Config updates: partial `PATCH` merges over existing config; `max_positions=0` and `cooldown_seconds=-1` are rejected.
- Statistics with no history return zeros/`None`s.

No test ever calls `on_new_candle()` on a registered strategy through `StrategyManager` and asserts on the resulting signal — actual signal generation is untested at the integration level; only the registry/lifecycle/config CRUD layer is covered.

---

## 6. Summary — what you can and can't do with it today

**You can, right now:**
- List it, inspect its status/health/config via REST.
- Edit its `StrategyConfig` fields via `PATCH /api/v1/strategies/Demo/config`.
- Flip its DB `status` through the enable/disable/pause/resume lifecycle and see that reflected over the WebSocket.

**You cannot, as the code stands today:**
- Make it generate a real signal, since nothing feeds it candles.
- Have it place a trade — even if it were wired up, it only ever emits `HOLD`.
- Configure its placeholder `symbol`/`timeframe` from the API, Settings, or database — those are hardcoded constructor defaults.
- Rely on `priority`, `max_positions`, `max_trades_per_day`, `trading_session`, `risk_profile`, or `cooldown_seconds` to actually constrain anything — they're stored but not enforced anywhere yet.

If you want a real strategy, the next step is implementing a new `Strategy` subclass next to `demo_strategy.py` with real indicator logic, registering it in `api/dependencies/strategy.py`, **and** closing the wiring gap so something in the live pipeline actually calls `StrategyManager.on_new_candle()` with real market candles.
