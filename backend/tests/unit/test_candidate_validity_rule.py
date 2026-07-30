"""
tests/unit/test_candidate_validity_rule.py

CandidateValidityRule — Instrument Selection & Option Resolution
Framework's fix: this is the rule that was silently rejecting EVERY
decision for a Strategy-Builder-authored strategy before resolution
existed (request.symbol was always a raw underlying id, never a real
scanner-visible option trading_symbol — see decision.py's module
docstring). is_option_trade=False is the bypass for a direct
underlying/index trade, which has no option contract to validate at all.
"""

from datetime import UTC, datetime

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.decision import DecisionRequest
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.market_session import MarketSession
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_context import DecisionContext
from src.services.decision_rules.candidate_validity_rule import CandidateValidityRule

_CONFIG = DecisionConfiguration(
    min_confidence_score=0.0, cooldown_seconds=0.0, duplicate_window_seconds=0.0,
    allowed_sessions=frozenset(MarketSession), max_pending_decisions=100, stale_data_max_age_seconds=3600.0,
    decision_cache_ttl_seconds=300.0, history_max_size=100,
    weight_strategy_confidence=1.0, weight_scanner_score=1.0, weight_context_score=1.0, weight_data_freshness=1.0,
)


def _request(*, is_option_trade: bool = True, symbol: str = "NIFTY24JAN25000CE") -> DecisionRequest:
    return DecisionRequest(
        strategy_name="MyStrategy", underlying="NIFTY", symbol=symbol, signal_timestamp=datetime.now(UTC),
        requested_at=datetime.now(UTC), signal_type=SignalType.BUY_CALL, is_option_trade=is_option_trade,
    )


def _context(candidate: CandidateInstrument | None) -> DecisionContext:
    return DecisionContext(candidate=candidate, market_context=None, current_position=None, open_orders=[], wallet=None, now=datetime.now(UTC), config=_CONFIG)


def _candidate(validation_status: ValidationStatus, rejected_filters: list[str] | None = None) -> CandidateInstrument:
    return CandidateInstrument(
        trading_symbol="NIFTY24JAN25000CE", security_id="123", strike=25000.0, option_type=OptionType.CALL,
        expiry=datetime(2027, 1, 1).date(), status=InstrumentStatus.ACTIVE,
        ltp=100.0, volume=1000, bid=99.0, ask=101.0, validation_status=validation_status, rejected_filters=rejected_filters or [],
    )


class TestOptionTrade:
    def test_no_candidate_is_rejected(self):
        result = CandidateValidityRule().check(_request(), _context(None))
        assert result.passed is False
        assert "not present in current scanner output" in result.reason

    def test_accepted_candidate_passes(self):
        result = CandidateValidityRule().check(_request(), _context(_candidate(ValidationStatus.ACCEPTED)))
        assert result.passed is True

    def test_rejected_candidate_is_rejected_with_scanner_reason(self):
        result = CandidateValidityRule().check(_request(), _context(_candidate(ValidationStatus.REJECTED, rejected_filters=["Low Liquidity"])))
        assert result.passed is False
        assert "Low Liquidity" in result.reason


class TestUnderlyingTrade:
    def test_no_candidate_passes_when_not_an_option_trade(self):
        """The bug this framework fixes: a direct underlying/index trade has no option
        contract to look up — this must not be treated the same as a missing option."""
        result = CandidateValidityRule().check(_request(is_option_trade=False), _context(None))
        assert result.passed is True

    def test_still_bypasses_even_if_a_candidate_happens_to_be_set(self):
        result = CandidateValidityRule().check(_request(is_option_trade=False), _context(_candidate(ValidationStatus.REJECTED)))
        assert result.passed is True
