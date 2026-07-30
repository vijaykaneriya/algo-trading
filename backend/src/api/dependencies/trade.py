"""
api/dependencies/trade.py

FastAPI dependency providers for the Trade Management Engine.

Singleton, same reasoning as SignalEngine/BrokerRegistry/RiskManager:
TradeManagementEngine holds real state (every ManagedTrade, partial-exit
and break-even history) that must survive across requests for
monitoring, reconciliation, and "no duplicate exits" to mean anything.

TradeMonitor (the background asyncio loop) is constructed here too but
NOT auto-started — same scoping choice as CandleBuilder (Step 8) and
StrategyManager (Step 6) before their live integration: this step wires
a fully working, independently testable engine; deciding when the
background loop actually starts running against a live broker is a
follow-on integration decision.

Step 13 enhancement additions:
  - _build_stop_loss_strategy()/_build_target_strategy(): name -> concrete
    Strategy lookups via STOP_LOSS_STRATEGIES/TARGET_STRATEGIES, used by
    the new /trade/update-stoploss and /trade/update-target routes.
  - _on_trades_changed(): TradeMonitor's persistence hook. Persists every
    terminal trade (record_managed_trade — the same call exit_trade/
    squareoff_all already make) and writes an audit log entry for every
    change (terminal or not, e.g. a ladder rung or breakeven trigger).
    Imports get_persistence_service/get_audit_service directly, the same
    way this module already imports get_broker directly — plain module
    functions returning existing singletons, not new state.

Bug-fix pass addition:
  - _on_trade_event()/_persist_position_opened()/_persist_position_closed():
    subscribed directly to TradeManagementEngine.on_event() (not via
    TradeMonitor, since TRADE_OPENED/TRADE_RECOVERED fire from reconcile()
    too — e.g. at startup, before TradeMonitor's tick loop has run even
    once). Writes PositionModel rows via the new
    PersistenceService.record_position_opened()/record_position_closed(),
    fixing the previously-empty `positions` table. on_event() callbacks
    are synchronous (matching every other engine's event system in this
    codebase), so each one schedules its actual async persistence work
    with asyncio.create_task() — the same pattern TradingOrchestrator's
    own event routing already uses. _position_db_ids is in-memory only:
    on a process restart, a recovered position gets a fresh row (exactly
    like it already gets a fresh ManagedTrade.trade_id — recovery has
    never had cross-restart identity continuity in this codebase, so this
    doesn't newly introduce that limitation).
"""

import asyncio
from datetime import datetime, time, timezone
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from loguru import logger

from src.core.config import Settings, get_settings
from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.domain.interfaces.stop_loss_strategy import StopLossStrategy
from src.domain.interfaces.target_strategy import TargetStrategy
from src.services.stop_loss_strategies import STOP_LOSS_STRATEGIES
from src.services.target_strategies import TARGET_STRATEGIES
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine
from src.services.trade_monitor import TradeMonitor


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))


def _parse_percents(value: str) -> tuple[float, ...]:
    return tuple(float(p.strip()) for p in value.split(",") if p.strip())


def _build_config(settings: Settings) -> TradeManagementConfig:
    return TradeManagementConfig(
        initial_stop_loss_percent=settings.tme_initial_stop_loss_percent,
        initial_target_percent=settings.tme_initial_target_percent,
        initial_trailing_stop_percent=settings.tme_initial_trailing_stop_percent,
        breakeven_trigger_percent=settings.tme_breakeven_trigger_percent,
        partial_exit_trigger_percent=settings.tme_partial_exit_trigger_percent,
        partial_exit_percent=settings.tme_partial_exit_percent,
        partial_exit_quantity=settings.tme_partial_exit_quantity,
        market_close_exit_time=_parse_hhmm(settings.tme_market_close_exit_time),
        max_trade_duration_minutes=settings.tme_max_trade_duration_minutes,
        sync_interval_seconds=settings.tme_sync_interval_seconds,
        monitor_poll_interval_seconds=settings.tme_monitor_poll_interval_seconds,
        multi_target_percents=_parse_percents(settings.tme_multi_target_percents),
        multi_target_exit_percents=_parse_percents(settings.tme_multi_target_exit_percents),
        risk_reward_ratio=settings.tme_risk_reward_ratio,
        time_based_target_min_percent=settings.tme_time_based_target_min_percent,
        mtm_update_interval_seconds=settings.tme_mtm_update_interval_seconds,
        archive_after_seconds=settings.tme_archive_after_seconds,
    )


def _build_engine() -> TradeManagementEngine:
    from src.api.dependencies.broker import get_broker

    settings = get_settings()
    return TradeManagementEngine(get_broker(), _build_config(settings))


async def _on_trades_changed(trades: list[ManagedTrade]) -> None:
    """
    Audit trail only. record_managed_trade() (the `trades` table
    /trades/history reads) used to be called from here too — but this
    hook only ever sees trades monitor_tick() itself decided to change,
    never trades reconcile() finds already closed at the broker
    (_mark_closed_externally() — increasingly the dominant close path
    now that PositionPriceRouter drives PaperBroker.update_market_price()
    off live ticks, faster than this poll loop). That gap meant most
    live paper trades silently never reached /trades/history. Moved to
    _persist_managed_trade(), hung off the TRADE_CLOSED event instead —
    the one signal every closing path (monitor_tick, reconcile, and the
    manual exit/squareoff-all/emergency-exit routes) already emits
    uniformly and exactly once per trade (see trade_management_engine.py:
    _execute_full_exit/_mark_closed_externally/emergency_exit, each
    gated by trade.status.is_active so only one can ever fire per trade).
    The three manual routes' own direct record_managed_trade() calls were
    removed for the same reason — this hook now persists them too.
    """
    from src.api.dependencies.database import get_audit_service

    audit = get_audit_service()
    for trade in trades:
        try:
            await audit.log_trade_lifecycle_event(
                trade.trade_id, trade.status.value, {"symbol": trade.symbol, "remaining_quantity": trade.remaining_quantity}
            )
        except Exception as exc:
            logger.error(f"TradeMonitor audit hook: failed for trade {trade.trade_id}: {exc}")


_position_db_ids: dict[str, UUID] = {}  # trade_id -> PositionModel.id, in-memory only — see module docstring


def _on_trade_event(event: TradeEvent) -> None:
    if event.event_type in (TradeEventType.TRADE_OPENED, TradeEventType.TRADE_RECOVERED):
        asyncio.create_task(_persist_position_opened(event))
    elif event.event_type is TradeEventType.TRADE_CLOSED:
        asyncio.create_task(_persist_position_closed(event))
        asyncio.create_task(_persist_managed_trade(event))


async def _persist_managed_trade(event: TradeEvent) -> None:
    """The single authoritative record_managed_trade() call site — see _on_trades_changed's docstring."""
    from src.api.dependencies.database import get_persistence_service

    trade_id = event.payload["trade_id"]
    trade = _engine.get_trade(trade_id)
    if trade is None:
        return
    try:
        await get_persistence_service().record_managed_trade(trade)
    except Exception as exc:
        logger.error(f"TradeManagementEngine managed-trade persistence hook failed for {trade_id}: {exc}")


async def _persist_position_opened(event: TradeEvent) -> None:
    from src.api.dependencies.database import get_persistence_service

    trade_id = event.payload["trade_id"]
    trade = _engine.get_trade(trade_id)
    if trade is None:
        return
    try:
        row = await get_persistence_service().record_position_opened(trade)
        _position_db_ids[trade_id] = row.id
    except Exception as exc:
        logger.error(f"TradeManagementEngine position-open persistence hook failed for {trade_id}: {exc}")


async def _persist_position_closed(event: TradeEvent) -> None:
    from src.api.dependencies.database import get_persistence_service

    trade_id = event.payload["trade_id"]
    position_id = _position_db_ids.pop(trade_id, None)
    if position_id is None:
        return  # never recorded as opened (e.g. its own record_position_opened call failed) — nothing to close
    trade = _engine.get_trade(trade_id)
    if trade is None:
        return
    try:
        exit_time = trade.exit_time or datetime.now(timezone.utc)
        await get_persistence_service().record_position_closed(position_id, trade.current_price, exit_time)
    except Exception as exc:
        logger.error(f"TradeManagementEngine position-close persistence hook failed for {trade_id}: {exc}")


_engine = _build_engine()
_engine.on_event(_on_trade_event)
_settings = get_settings()
_monitor = TradeMonitor(
    _engine,
    poll_interval_seconds=_settings.tme_monitor_poll_interval_seconds,
    sync_interval_seconds=_settings.tme_sync_interval_seconds,
    on_trades_changed=_on_trades_changed,
    archive_interval_seconds=_settings.tme_archive_interval_seconds,
)

_config = _build_config(_settings)


def get_trade_management_engine() -> TradeManagementEngine:
    return _engine


def get_trade_monitor() -> TradeMonitor:
    return _monitor


def build_stop_loss_strategy(name: str) -> StopLossStrategy:
    strategy_cls = STOP_LOSS_STRATEGIES.get(name.upper())
    if strategy_cls is None:
        raise ValueError(f"Unknown stop-loss strategy '{name}'. Valid: {sorted(STOP_LOSS_STRATEGIES)}")
    return strategy_cls(_config)


def build_target_strategy(name: str) -> TargetStrategy:
    strategy_cls = TARGET_STRATEGIES.get(name.upper())
    if strategy_cls is None:
        raise ValueError(f"Unknown target strategy '{name}'. Valid: {sorted(TARGET_STRATEGIES)}")
    return strategy_cls(_config)


TradeManagementEngineDep = Annotated[TradeManagementEngine, Depends(get_trade_management_engine)]
TradeMonitorDep = Annotated[TradeMonitor, Depends(get_trade_monitor)]
