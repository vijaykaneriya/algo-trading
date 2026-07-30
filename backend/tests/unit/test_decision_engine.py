"""
tests/unit/test_decision_engine.py

New baseline smoke test file for DecisionEngine — none existed before
this step (Paper Trading Readiness). Uses real DecisionValidator/
DecisionPipeline (with a real DecisionRule, ExistingPositionRule)/
ConfidenceScorer/DecisionCache/DecisionPublisher/DecisionConfiguration —
all cheap, concrete classes, and a real PaperBroker (for current-position
lookups). Only CandidateSource/MarketContextProvider are mocked
(Protocol-shaped, matching test_trading_orchestrator.py's established
MagicMock() style for exactly this kind of external-data seam). Covers
APPROVED, REJECTED, and HOLD paths.
"""

from datetime import UTC, datetime
from unittest.mock import MagicMock

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.market_session import MarketSession
from src.domain.entities.order import OrderRequest, OrderSide, OrderType
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.confidence_scorer import ConfidenceScorer
from src.services.decision_cache import DecisionCache
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_engine import DecisionEngine
from src.services.decision_pipeline import DecisionPipeline
from src.services.decision_publisher import DecisionPublisher
from src.services.decision_rules.candidate_validity_rule import CandidateValidityRule
from src.services.decision_rules.existing_position_rule import ExistingPositionRule
from src.services.decision_validator import DecisionValidator
from src.services.risk_config import RiskConfig

_BROKER_CONFIG = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)
_DECISION_CONFIG = DecisionConfiguration(
    min_confidence_score=0.0,  # guarantees APPROVED never gets downgraded to WAIT by the confidence gate in this smoke test
    cooldown_seconds=0.0,
    duplicate_window_seconds=0.0,
    allowed_sessions=frozenset(MarketSession),
    max_pending_decisions=100,
    stale_data_max_age_seconds=3600.0,
    decision_cache_ttl_seconds=300.0,
    history_max_size=100,
    weight_strategy_confidence=1.0,
    weight_scanner_score=1.0,
    weight_context_score=1.0,
    weight_data_freshness=1.0,
)


async def _engine_and_broker() -> tuple[DecisionEngine, PaperBroker]:
    broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
    await broker.start()
    candidate_source = MagicMock(get_candidates=MagicMock(return_value=[]), get_rejected=MagicMock(return_value=[]))
    context_provider = MagicMock(get_current=MagicMock(return_value=None))
    engine = DecisionEngine(
        candidate_source, context_provider, broker,
        DecisionValidator(), DecisionPipeline([ExistingPositionRule()]), ConfidenceScorer(),
        DecisionCache(_DECISION_CONFIG.decision_cache_ttl_seconds, _DECISION_CONFIG.history_max_size),
        DecisionPublisher(), _DECISION_CONFIG,
    )
    return engine, broker


def _request(symbol: str = "NIFTY24JAN25000CE", signal_type: SignalType = SignalType.BUY_CALL) -> DecisionRequest:
    return DecisionRequest(
        strategy_name="MyStrategy", underlying="NIFTY", symbol=symbol, signal_type=signal_type,
        signal_timestamp=datetime.now(UTC), requested_at=datetime.now(UTC), reasons=["test"],
    )


class TestApprovedPath:
    async def test_a_fresh_symbol_with_no_existing_position_is_approved(self):
        engine, _ = await _engine_and_broker()
        result = await engine.evaluate(_request())
        assert result.status == DecisionStatus.APPROVED
        assert result.confidence_score > 0


class TestHoldPath:
    async def test_a_hold_signal_short_circuits_to_hold(self):
        engine, _ = await _engine_and_broker()
        result = await engine.evaluate(_request(signal_type=SignalType.HOLD))
        assert result.status == DecisionStatus.HOLD


class TestRejectedPath:
    async def test_an_existing_open_position_rejects_a_new_entry(self):
        engine, broker = await _engine_and_broker()
        await broker.place_order(OrderRequest(
            symbol="NIFTY24JAN25000CE", side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=50,
            strategy_name="MyStrategy", reference_price=100.0,
        ))

        result = await engine.evaluate(_request())

        assert result.status == DecisionStatus.REJECTED
        assert "Position already open" in result.decision_reasons[0]

    async def test_validation_failure_is_also_rejected(self):
        engine, _ = await _engine_and_broker()
        result = await engine.evaluate(_request(symbol=""))
        assert result.status == DecisionStatus.REJECTED


async def _engine_with_candidate_validity() -> tuple[DecisionEngine, PaperBroker]:
    """A pipeline that actually includes CandidateValidityRule — TestApprovedPath/TestRejectedPath
    above deliberately don't (they test ExistingPositionRule in isolation), which is exactly why
    the Instrument Selection & Option Resolution Framework's bug fix needs its own coverage here."""
    broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
    await broker.start()
    candidate_source = MagicMock(get_candidates=MagicMock(return_value=[]), get_rejected=MagicMock(return_value=[]))
    context_provider = MagicMock(get_current=MagicMock(return_value=None))
    engine = DecisionEngine(
        candidate_source, context_provider, broker,
        DecisionValidator(), DecisionPipeline([CandidateValidityRule(), ExistingPositionRule()]), ConfidenceScorer(),
        DecisionCache(_DECISION_CONFIG.decision_cache_ttl_seconds, _DECISION_CONFIG.history_max_size),
        DecisionPublisher(), _DECISION_CONFIG,
    )
    return engine, broker


def _resolved_candidate() -> CandidateInstrument:
    return CandidateInstrument(
        trading_symbol="NIFTY-2026-07-30-25000-CE", security_id="123456", strike=25000.0, option_type=OptionType.CALL,
        expiry=datetime(2026, 7, 30).date(), status=InstrumentStatus.ACTIVE,
        ltp=120.0, volume=5000, bid=119.0, ask=121.0, validation_status=ValidationStatus.ACCEPTED, timestamp=datetime.now(UTC),
    )


class TestResolvedCandidateFix:
    """Instrument Selection & Option Resolution Framework: before resolved_candidate/is_option_trade
    existed, DecisionEngine.evaluate() always looked request.symbol up in the (single-underlying)
    Scanner's own candidate pool — a raw underlying id like "13" never matches a real option
    trading_symbol, so CandidateValidityRule always rejected. These tests prove both halves: the
    regression it fixes, and the fix itself."""

    async def test_a_raw_underlying_symbol_with_no_scanner_match_is_rejected(self):
        """The bug, still real for any caller that doesn't resolve — request.symbol alone was
        never enough for a real option contract."""
        engine, _ = await _engine_with_candidate_validity()
        result = await engine.evaluate(_request(symbol="13"))
        assert result.status == DecisionStatus.REJECTED
        assert "not present in current scanner output" in result.decision_reasons[0]

    async def test_a_resolved_candidate_bypasses_the_scanner_lookup_and_is_approved(self):
        engine, _ = await _engine_with_candidate_validity()
        request = DecisionRequest(
            strategy_name="MyStrategy", underlying="NIFTY", symbol="13", signal_type=SignalType.BUY_CALL,
            signal_timestamp=datetime.now(UTC), requested_at=datetime.now(UTC), reasons=["test"],
            resolved_candidate=_resolved_candidate(),
        )
        result = await engine.evaluate(request)
        assert result.status == DecisionStatus.APPROVED
        assert result.instrument == "13"  # DecisionResult.instrument still reflects request.symbol, not the candidate's own trading_symbol

    async def test_is_option_trade_false_bypasses_the_scanner_lookup_for_a_direct_underlying_trade(self):
        engine, _ = await _engine_with_candidate_validity()
        request = DecisionRequest(
            strategy_name="MyStrategy", underlying="NIFTY", symbol="13", signal_type=SignalType.BUY_CALL,
            signal_timestamp=datetime.now(UTC), requested_at=datetime.now(UTC), reasons=["test"],
            is_option_trade=False,
        )
        result = await engine.evaluate(request)
        assert result.status == DecisionStatus.APPROVED


class TestReferencePricePropagation:
    """2026-07-29 incident: TradingOrchestrator._reference_price_for() re-queried the
    Scanner's currently ACCEPTED-only candidate pool for a price, which was empty all
    day, so every live order filled at price=0.0. The real LTP was sitting right here
    the whole time — resolved_candidate.ltp, fetched fresh by InstrumentResolutionService's
    live option-chain call at decision time — it just never survived onto DecisionResult
    for the orchestrator to read. These tests cover DecisionEngine's half of the fix:
    DecisionResult.reference_price must carry that already-resolved price forward."""

    async def test_a_resolved_candidates_ltp_is_carried_onto_the_decision_result(self):
        engine, _ = await _engine_with_candidate_validity()
        request = DecisionRequest(
            strategy_name="MyStrategy", underlying="NIFTY", symbol="13", signal_type=SignalType.BUY_CALL,
            signal_timestamp=datetime.now(UTC), requested_at=datetime.now(UTC), reasons=["test"],
            resolved_candidate=_resolved_candidate(),
        )
        result = await engine.evaluate(request)
        assert result.status == DecisionStatus.APPROVED
        assert result.reference_price == 120.0  # _resolved_candidate()'s ltp

    async def test_no_candidate_leaves_reference_price_none_rather_than_a_fabricated_zero(self):
        engine, _ = await _engine_with_candidate_validity()
        request = DecisionRequest(
            strategy_name="MyStrategy", underlying="NIFTY", symbol="13", signal_type=SignalType.BUY_CALL,
            signal_timestamp=datetime.now(UTC), requested_at=datetime.now(UTC), reasons=["test"],
            is_option_trade=False,
        )
        result = await engine.evaluate(request)
        assert result.status == DecisionStatus.APPROVED
        assert result.reference_price is None
