"""
tests/unit/test_persistence_service.py

New baseline test file for PersistenceService — none existed before this
step. Scoped to the Paper Trading Readiness additions (record_decision(),
record_order()'s new strategy_id population) — not a backfill of every
pre-existing record_*() method's coverage, which is a separate, larger,
unrelated task.
"""

from datetime import UTC, datetime

from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.order import Order, OrderSide, OrderStatus, OrderType
from src.domain.entities.signal import SignalType
from src.services.persistence_service import PersistenceService


def _decision_request(strategy_name: str = "MyStrategy") -> DecisionRequest:
    return DecisionRequest(
        strategy_name=strategy_name,
        underlying="NIFTY",
        symbol="NIFTY24JAN25000CE",
        signal_type=SignalType.BUY_CALL,
        signal_timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        requested_at=datetime(2026, 1, 1, tzinfo=UTC),
        reasons=["EMA crossed above"],
        strategy_confidence=None,
    )


def _decision_result(status: DecisionStatus = DecisionStatus.APPROVED, confidence: float = 72.5) -> DecisionResult:
    return DecisionResult(
        status=status,
        instrument="NIFTY24JAN25000CE",
        underlying="NIFTY",
        expiry=None,
        strike=None,
        option_type=None,
        signal_direction=SignalType.BUY_CALL,
        strategy_name="MyStrategy",
        decision_timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        decision_reasons=["Confidence above minimum"],
        context_score=80.0,
        scanner_score=65.0,
        confidence_score=confidence,
    )


def _order(strategy_name: str = "MyStrategy") -> Order:
    return Order(
        order_id="ORD-1",
        symbol="NIFTY24JAN25000CE",
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=50,
        strategy_name=strategy_name,
        status=OrderStatus.FILLED,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestRecordDecision:
    async def test_persists_the_real_outcome(self, session_factory):
        persistence = PersistenceService(session_factory)
        row = await persistence.record_decision(_decision_request(), _decision_result())

        assert row.symbol == "NIFTY24JAN25000CE"
        assert row.underlying == "NIFTY"
        assert row.status == "APPROVED"
        assert row.signal_type == "BUY_CALL"
        assert row.confidence_score == 72.5
        assert row.context_score == 80.0
        assert row.scanner_score == 65.0
        assert row.reasons == ["Confidence above minimum"]

    async def test_persists_rejected_decisions_too(self, session_factory):
        persistence = PersistenceService(session_factory)
        row = await persistence.record_decision(_decision_request(), _decision_result(status=DecisionStatus.REJECTED, confidence=0.0))
        assert row.status == "REJECTED"

    async def test_creates_and_links_the_strategy(self, session_factory):
        persistence = PersistenceService(session_factory)
        row = await persistence.record_decision(_decision_request("NewStrategy"), _decision_result())
        assert row.strategy_id is not None
        assert row.strategy_name == "NewStrategy"


class TestRecordOrderStrategyLinkage:
    async def test_populates_strategy_id(self, session_factory):
        persistence = PersistenceService(session_factory)
        row = await persistence.record_order(_order("MyStrategy"))
        assert row.strategy_id is not None
        assert row.strategy_name == "MyStrategy"

    async def test_decision_id_stays_unpopulated(self, session_factory):
        """Documented scope boundary — see record_order()'s own docstring."""
        persistence = PersistenceService(session_factory)
        row = await persistence.record_order(_order())
        assert row.decision_id is None
