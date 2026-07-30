"""
tests/unit/test_builder_trade_exit_listener.py

Covers BuilderTradeExitListener.apply_exit_rules() — the async coroutine
the sync on_event() callback schedules (see the module's own docstring
for why tests call this directly rather than __call__). Uses a real
StrategyRegistryService (in-memory SQLite, same session_factory fixture
test_strategy_registry_service.py uses) and a real TradeManagementEngine
with a mocked broker — both are cheap, pure-Python-plus-SQLite in this
test setup, no need to fake them.
"""

from datetime import datetime, time, timezone
from unittest.mock import MagicMock

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.position import OptionType
from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.domain.entities.trade_status import TradeStatus
from src.services.builder_trade_exit_listener import BuilderTradeExitListener
from src.services.persistence_service import PersistenceService
from src.services.strategy_manager import StrategyManager
from src.services.strategy_registry_service import StrategyRegistryService
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine

_STRATEGY_CONFIG = StrategyConfig(
    priority=0, max_positions=1, max_trades_per_day=5, trading_session="ANY", risk_profile="STANDARD",
    cooldown_seconds=300, execution_mode="PAPER",
)

_TRADE_CONFIG = TradeManagementConfig(
    initial_stop_loss_percent=1.0,
    initial_target_percent=2.0,
    initial_trailing_stop_percent=0.5,
    breakeven_trigger_percent=1.0,
    partial_exit_trigger_percent=1.5,
    partial_exit_percent=50.0,
    partial_exit_quantity=0,
    market_close_exit_time=time(15, 20),
    max_trade_duration_minutes=0,
    sync_interval_seconds=5.0,
    monitor_poll_interval_seconds=1.0,
)


def _block(rule_type: str, **params) -> dict:
    return {"id": rule_type.lower(), "type": rule_type, "enabled": params.pop("enabled", True), "order": 0, "params": params}


def _definition(*exit_blocks: dict) -> dict:
    return {
        "metadata": {"author": None, "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {"exchange": None, "segment": None, "instrument_type": None, "watchlist": None,
                              "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None},
        "entry_rules": {"operator": "AND", "blocks": [_block("EMA_CROSS", fastPeriod=9, slowPeriod=21)]},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": list(exit_blocks)},
    }


def _trade_engine() -> TradeManagementEngine:
    return TradeManagementEngine(broker=MagicMock(), config=_TRADE_CONFIG)


def _seed_trade(engine: TradeManagementEngine, *, trade_id: str, symbol: str, strategy_name: str) -> ManagedTrade:
    trade = ManagedTrade(
        trade_id=trade_id, symbol=symbol, strategy_name=strategy_name, option_type=OptionType.CALL,
        status=TradeStatus.OPEN, original_quantity=50, remaining_quantity=50, entry_price=100.0,
        average_price=100.0, current_price=100.0, stop_loss_price=95.0, target_price=110.0,
        trailing_stop_percent=0.0, highest_price_since_entry=100.0, breakeven_triggered=False,
        entry_time=datetime.now(timezone.utc),
    )
    engine._trades[symbol] = trade
    return trade


def _event(trade_id: str, symbol: str) -> TradeEvent:
    return TradeEvent(TradeEventType.TRADE_OPENED, {"trade_id": trade_id, "symbol": symbol, "status": "OPEN"})


async def _registry(session_factory) -> StrategyRegistryService:
    return StrategyRegistryService(StrategyManager(), PersistenceService(session_factory), _STRATEGY_CONFIG)


class TestNoOpCases:
    async def test_unknown_trade_id_is_a_no_op(self, session_factory):
        registry = await _registry(session_factory)
        trade_engine = _trade_engine()
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-does-not-exist", "NIFTY"))  # must not raise

    async def test_non_builder_strategy_is_a_no_op(self, session_factory):
        registry = await _registry(session_factory)
        trade_engine = _trade_engine()
        _seed_trade(trade_engine, trade_id="MT-1", symbol="NIFTY", strategy_name="NoSuchStrategy")
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-1", "NIFTY"))

        assert "NIFTY" not in trade_engine._target_ladders


class TestExitRuleApplication:
    async def test_fixed_target_registers_a_target_strategy(self, session_factory):
        registry = await _registry(session_factory)
        await registry.create_strategy("BuilderStrat", description=None, category="general", definition=_definition(_block("FIXED_TARGET", percent=3)))
        trade_engine = _trade_engine()
        _seed_trade(trade_engine, trade_id="MT-1", symbol="NIFTY", strategy_name="BuilderStrat")
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-1", "NIFTY"))

        assert trade_engine._target_ladders["NIFTY"] == [100.0 * 1.03]

    async def test_trailing_stop_sets_the_trade_s_trailing_percent(self, session_factory):
        registry = await _registry(session_factory)
        await registry.create_strategy("BuilderStrat", description=None, category="general", definition=_definition(_block("TRAILING_STOP", trailPercent=2.5)))
        trade_engine = _trade_engine()
        trade = _seed_trade(trade_engine, trade_id="MT-1", symbol="NIFTY", strategy_name="BuilderStrat")
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-1", "NIFTY"))

        assert trade.trailing_stop_percent == 2.5

    async def test_disabled_exit_block_is_skipped(self, session_factory):
        registry = await _registry(session_factory)
        block = _block("FIXED_TARGET", percent=3, enabled=False)
        await registry.create_strategy("BuilderStrat", description=None, category="general", definition=_definition(block))
        trade_engine = _trade_engine()
        _seed_trade(trade_engine, trade_id="MT-1", symbol="NIFTY", strategy_name="BuilderStrat")
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-1", "NIFTY"))

        assert "NIFTY" not in trade_engine._target_ladders

    async def test_multiple_exit_rules_are_all_applied(self, session_factory):
        registry = await _registry(session_factory)
        definition = _definition(_block("FIXED_TARGET", percent=3), _block("TRAILING_STOP", trailPercent=1.5))
        await registry.create_strategy("BuilderStrat", description=None, category="general", definition=definition)
        trade_engine = _trade_engine()
        trade = _seed_trade(trade_engine, trade_id="MT-1", symbol="NIFTY", strategy_name="BuilderStrat")
        listener = BuilderTradeExitListener(trade_engine, registry, _TRADE_CONFIG)

        await listener.apply_exit_rules(_event("MT-1", "NIFTY"))

        assert "NIFTY" in trade_engine._target_ladders
        assert trade.trailing_stop_percent == 1.5
