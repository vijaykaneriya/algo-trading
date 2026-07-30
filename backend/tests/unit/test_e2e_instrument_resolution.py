"""
tests/unit/test_e2e_instrument_resolution.py

Instrument Selection & Option Resolution Framework — the end-to-end
regression test for the bug this framework fixes (see decision.py's
module docstring and test_decision_engine.py::TestResolvedCandidateFix
for the isolated proof): real Tick -> CandleBuilder -> BuilderStrategyEvaluator
-> SignalEngine -> DecisionMonitor -> InstrumentResolutionService ->
DecisionEngine, with a REAL DecisionPipeline that includes
CandidateValidityRule (deliberately absent from test_decision_engine.py's
own smoke tests, which test ExistingPositionRule in isolation) — proving
a live signal actually reaches APPROVED with a real resolved contract,
not silently rejected.

Only the Dhan boundary is faked (FakeInstrumentProvider) — every other
engine is real, following this session's established end-to-end
convention (see test_e2e_paper_trading.py).

Covers both paths:
  - a new-style strategy (underlying_type/underlying/trading_instrument
    set) resolving a real option contract.
  - an old-style strategy (only the deprecated raw `symbol` field set) —
    backward compatibility — resolving via _legacy_market_selection into
    an UNDERLYING-mode trade, proving it's genuinely fixed, not just left
    broken in a documented way.
"""

from datetime import UTC, date, datetime, timedelta

from src.domain.entities.decision import DecisionStatus
from src.domain.entities.market_session import MarketSession
from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.tick import Tick
from src.domain.entities.timeframe import Timeframe
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.candle_builder import CandleBuilder
from src.services.confidence_scorer import ConfidenceScorer
from src.services.decision_cache import DecisionCache
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_engine import DecisionEngine
from src.services.decision_monitor import DecisionMonitor
from src.services.decision_pipeline import DecisionPipeline
from src.services.decision_publisher import DecisionPublisher
from src.services.decision_rules.candidate_validity_rule import CandidateValidityRule
from src.services.decision_rules.existing_position_rule import ExistingPositionRule
from src.services.decision_validator import DecisionValidator
from src.services.expiry_resolver import ExpiryResolver
from src.services.expiry_selector import ExpirySelector
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.indicator_service import IndicatorService
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_resolution_service import InstrumentResolutionService
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.persistence_service import PersistenceService
from src.services.risk_config import RiskConfig
from src.services.signal_engine import SignalEngine
from src.services.strategy_manager import StrategyManager
from src.services.strategy_registry_service import StrategyRegistryService
from src.services.strike_selector import StrikeSelector
from unittest.mock import MagicMock

_NIFTY_EXPIRY = date(2026, 7, 30)
_NIFTY_ATM_STRIKE = 25000.0


def _leg(security_id: int, last_price: float) -> dict:
    return {"security_id": security_id, "last_price": last_price}


class FakeInstrumentProvider(InstrumentProvider):
    """The only faked boundary — a deterministic Dhan stand-in, same pattern as
    test_instrument_resolution_service.py's own fake."""

    def __init__(self) -> None:
        self._strikes = {_NIFTY_ATM_STRIKE + i * 50: {"ce": _leg(int((_NIFTY_ATM_STRIKE + i * 50) * 10 + 1), 120.0), "pe": _leg(int((_NIFTY_ATM_STRIKE + i * 50) * 10 + 2), 110.0)} for i in range(-6, 7)}

    async def start(self) -> None:
        pass

    async def get_expiry_list(self, underlying_scrip: int, underlying_segment: str) -> list[date]:
        return [_NIFTY_EXPIRY]

    async def get_option_chain(self, underlying_scrip: int, underlying_segment: str, expiry: date) -> dict:
        return {"last_price": _NIFTY_ATM_STRIKE, "strikes": self._strikes}


_VWAP_ABOVE_ENTRY = {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "enabled": True, "order": 0, "params": {"direction": "ABOVE"}}]}
_FIXED_TARGET_EXIT = {"blocks": [{"id": "x1", "type": "FIXED_TARGET", "enabled": True, "order": 0, "params": {"percent": 2}}]}


def _options_definition(underlying: str = "NIFTY_50") -> dict:
    return {
        "metadata": {"author": "tester", "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {
            "exchange": "NSE", "segment": None, "instrument_type": None, "symbol": None, "watchlist": None,
            "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None,
            "underlying_type": "INDEX", "underlying": underlying, "trading_instrument": "OPTIONS",
            "option_direction": "SIGNAL_DECIDES", "strike_selection": "ATM", "expiry_selection": "CURRENT_WEEKLY",
        },
        "entry_rules": _VWAP_ABOVE_ENTRY,
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": _FIXED_TARGET_EXIT,
    }


def _legacy_definition(symbol: str = "13") -> dict:
    return {
        "metadata": {"author": "tester", "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {
            "exchange": "NSE", "segment": None, "instrument_type": None, "symbol": symbol, "watchlist": None,
            "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None,
            "underlying_type": None, "underlying": None, "trading_instrument": None,
            "option_direction": None, "strike_selection": None, "expiry_selection": None,
        },
        "entry_rules": _VWAP_ABOVE_ENTRY,
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": _FIXED_TARGET_EXIT,
    }


class _Harness:
    def __init__(self, session_factory):
        self.persistence = PersistenceService(session_factory)
        self.session_factory = session_factory

        self.manager = StrategyManager()
        self.signal_engine = SignalEngine()
        self.candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        self.runtime = LiveStrategyRuntime(self.manager, IndicatorService(), self.signal_engine, self.candle_builder, timeframe=Timeframe.ONE_MINUTE)
        self.underlying_registry = IndexUnderlyingRegistry()

        self.registry = StrategyRegistryService(
            self.manager, self.persistence, StrategyConfig(), runtime=self.runtime, underlying_registry=self.underlying_registry
        )

        broker_config = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
        risk_config = RiskConfig(
            default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
            max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
        )
        self.broker = PaperBroker(broker_config, risk_config)

        decision_config = DecisionConfiguration(
            min_confidence_score=0.0, cooldown_seconds=0.0, duplicate_window_seconds=0.0,
            allowed_sessions=frozenset(MarketSession), max_pending_decisions=100, stale_data_max_age_seconds=3600.0,
            decision_cache_ttl_seconds=300.0, history_max_size=100,
            weight_strategy_confidence=1.0, weight_scanner_score=1.0, weight_context_score=1.0, weight_data_freshness=1.0,
        )
        candidate_source = MagicMock(get_candidates=MagicMock(return_value=[]), get_rejected=MagicMock(return_value=[]))
        context_provider = MagicMock(get_current=MagicMock(return_value=None))
        self.decision_engine = DecisionEngine(
            candidate_source, context_provider, self.broker,
            DecisionValidator(), DecisionPipeline([CandidateValidityRule(), ExistingPositionRule()]), ConfidenceScorer(),
            DecisionCache(decision_config.decision_cache_ttl_seconds, decision_config.history_max_size),
            DecisionPublisher(), decision_config,
        )

        self.resolution_service = InstrumentResolutionService(
            provider=FakeInstrumentProvider(), cache=InstrumentCache(3600.0, 10.0), underlying_registry=self.underlying_registry,
            strike_selector=StrikeSelector(), expiry_selector=ExpirySelector(ExpiryResolver()),
            default_monitor_range=3, deep_offset_count=5,
        )

        self.monitor = DecisionMonitor(
            self.signal_engine, self.decision_engine, persistence=self.persistence,
            strategy_registry=self.registry, resolution_service=self.resolution_service, underlying_registry=self.underlying_registry,
        )

    async def deploy(self, name: str, definition: dict) -> None:
        await self.registry.create_strategy(name, description=None, category="general", definition=definition)
        await self.registry.validate(name)
        await self.registry.publish(name)
        await self.registry.deploy(name)

    async def start(self) -> None:
        await self.broker.start()
        await self.monitor.start()

    def feed_bullish_candles(self, symbol: str) -> None:
        base = datetime(2026, 1, 1, 9, 15, tzinfo=UTC)
        self.candle_builder.process_tick(Tick(symbol=symbol, exchange="NSE_EQ", price=90, volume=1000, timestamp=base))
        self.candle_builder.process_tick(Tick(symbol=symbol, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=1)))
        self.candle_builder.process_tick(Tick(symbol=symbol, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=2)))


async def _drain_tasks() -> None:
    import asyncio

    for _ in range(20):
        pending = [t for t in asyncio.all_tasks() if not t.done() and t is not asyncio.current_task()]
        if not pending:
            return
        await asyncio.gather(*pending)
    raise AssertionError("event chain did not drain")


class TestNewStyleOptionsResolution:
    async def test_a_real_signal_resolves_a_real_contract_and_is_approved(self, session_factory):
        harness = _Harness(session_factory)
        await harness.deploy("MyOptionsStrategy", _options_definition())
        await harness.start()

        harness.feed_bullish_candles(symbol="13")  # deploy() auto-derived symbol="13" from underlying=NIFTY_50
        await _drain_tasks()

        async with UnitOfWork(session_factory) as uow:
            decisions = await uow.decisions.list_by_strategy("MyOptionsStrategy")

        assert len(decisions) == 1
        decision = decisions[0]
        assert decision.status == DecisionStatus.APPROVED.value
        # The regression proof: instrument is a REAL resolved option contract, not "13".
        assert decision.symbol != "13"
        assert "CE" in decision.symbol
        assert str(_NIFTY_ATM_STRIKE) in decision.symbol or f"{_NIFTY_ATM_STRIKE:g}" in decision.symbol


class TestBackwardCompatibility:
    async def test_a_legacy_raw_symbol_strategy_now_resolves_and_is_approved(self, session_factory):
        """Before this framework: this exact strategy's decisions were always silently
        REJECTED ("Instrument not present in current scanner output") — see
        test_decision_engine.py::TestResolvedCandidateFix for the isolated proof of the bug.
        This is the same scenario, wired through the real, deployed strategy path."""
        harness = _Harness(session_factory)
        await harness.deploy("MyLegacyStrategy", _legacy_definition(symbol="13"))
        await harness.start()

        harness.feed_bullish_candles(symbol="13")
        await _drain_tasks()

        async with UnitOfWork(session_factory) as uow:
            decisions = await uow.decisions.list_by_strategy("MyLegacyStrategy")

        assert len(decisions) == 1
        decision = decisions[0]
        assert decision.status == DecisionStatus.APPROVED.value
        assert decision.symbol == "13"  # UNDERLYING mode — correctly trades the raw index itself, not an option
