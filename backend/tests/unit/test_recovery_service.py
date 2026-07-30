"""
tests/unit/test_recovery_service.py

New baseline test file for RecoveryService — none existed before this
step. Scoped to the new strategy_registry= collaborator this step adds
(RecoveryService's pre-existing wallet-snapshot/TradeManagementEngine.
reconcile() behavior is unchanged and untested here — that's a separate,
larger, unrelated task). TradeManagementEngine is mocked (matching
test_trading_orchestrator.py's established style for engines whose
behavior isn't what's under test); StrategyRegistryService/
LiveStrategyRuntime are real, since that's the thing this step adds.
"""

from unittest.mock import AsyncMock, MagicMock

from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.timeframe import Timeframe
from src.services.indicator_service import IndicatorService
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.persistence_service import PersistenceService
from src.services.recovery_service import RecoveryService
from src.services.signal_engine import SignalEngine
from src.services.strategy_manager import StrategyManager
from src.services.strategy_registry_service import StrategyRegistryService
from src.services.trade_management_engine import ReconcileSummary

_DEFAULT_CONFIG = StrategyConfig(
    priority=0, max_positions=1, max_trades_per_day=5, trading_session="ANY", risk_profile="STANDARD",
    cooldown_seconds=300, execution_mode="PAPER",
)


def _definition(symbol: str) -> dict:
    return {
        "metadata": {"author": None, "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {"exchange": None, "segment": None, "instrument_type": None, "symbol": symbol, "watchlist": None,
                              "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None},
        "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "enabled": True, "order": 0, "params": {"direction": "ABOVE"}}]},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": [{"id": "x1", "type": "FIXED_TARGET", "enabled": True, "order": 0, "params": {"percent": 2}}]},
    }


def _mock_trade_management_engine() -> MagicMock:
    engine = MagicMock()
    engine.reconcile = AsyncMock(return_value=ReconcileSummary(adopted=[], closed_externally=[], discrepancies=[]))
    return engine


class TestRecoverFoldsInStrategyRegistry:
    async def test_recovers_a_deployed_strategy_and_folds_the_summary_in(self, session_factory):
        manager = StrategyManager()
        runtime = LiveStrategyRuntime(manager, IndicatorService(), SignalEngine(), timeframe=Timeframe.FIVE_MINUTE)
        persistence = PersistenceService(session_factory)
        registry = StrategyRegistryService(manager, persistence, _DEFAULT_CONFIG, runtime=runtime)

        await registry.create_strategy("Paper", description=None, category="general", definition=_definition("NIFTY"))
        await registry.validate("Paper")
        await registry.publish("Paper")
        await registry.deploy("Paper")
        runtime.stop("Paper")  # simulate the process having restarted — in-memory runtime state is gone

        recovery = RecoveryService(_mock_trade_management_engine(), persistence, "PAPER", strategy_registry=registry)

        summary = await recovery.recover()

        assert summary["strategies_registered"] == 1
        assert summary["strategies_skipped"] == 0
        assert "Paper" in manager.list_strategies()

    async def test_without_a_strategy_registry_defaults_to_zero(self, session_factory):
        persistence = PersistenceService(session_factory)
        recovery = RecoveryService(_mock_trade_management_engine(), persistence, "PAPER")  # no strategy_registry= — matches pre-existing behavior

        summary = await recovery.recover()

        assert summary["strategies_registered"] == 0
        assert summary["strategies_skipped"] == 0

    async def test_still_calls_trade_management_engine_reconcile(self, session_factory):
        """RecoveryService's pre-existing responsibility must be untouched by this addition."""
        engine = _mock_trade_management_engine()
        persistence = PersistenceService(session_factory)
        recovery = RecoveryService(engine, persistence, "PAPER")

        await recovery.recover()

        engine.reconcile.assert_awaited_once()
