"""
tests/unit/test_risk_manager.py

New baseline smoke test file for RiskManager — none existed before this
step (Paper Trading Readiness). Uses a real RiskRule implementation
(MaxQuantityRule — trade_size_rules.py), not a mock, since the rule
logic itself is cheap and real and mocking it would just test the
plumbing without proving the rule actually runs. Covers both an
APPROVED and a REJECTED path.
"""

from datetime import UTC, datetime, time

import pytest

from src.domain.entities.risk import RiskContext, TradeRequest
from src.services.risk_manager import RiskManager
from src.services.risk_manager_config import RiskManagerConfig
from src.services.risk_rules.trade_size_rules import MaxQuantityRule

_CONFIG = RiskManagerConfig(
    max_open_positions=5,
    max_daily_loss=5000.0,
    max_risk_per_trade_percent=2.0,
    max_quantity=100,
    cooldown_minutes=1,
    max_daily_trades=10,
    trading_hours_start=time(9, 15),
    trading_hours_end=time(15, 30),
    market_open_time=time(9, 15),
    market_close_time=time(15, 30),
    market_trading_days=frozenset({0, 1, 2, 3, 4}),
)


def _trade_request(quantity: int = 50) -> TradeRequest:
    return TradeRequest(
        symbol="NIFTY24JAN25000CE", quantity=quantity, reference_price=100.0, stop_loss_percent=1.0,
        strategy_name="MyStrategy", signal_timestamp=datetime(2026, 1, 1, tzinfo=UTC), requested_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _context() -> RiskContext:
    return RiskContext(open_positions_count=0, available_margin=50_000.0, net_worth=100_000.0, realised_pnl_today=0.0)


class TestApprovedPath:
    async def test_a_valid_trade_is_approved(self):
        manager = RiskManager([MaxQuantityRule(_CONFIG)], _CONFIG)
        decision = await manager.validate(_trade_request(quantity=50), _context())
        assert decision.status.value == "APPROVED"


class TestRejectedPath:
    async def test_a_trade_exceeding_max_quantity_is_rejected(self):
        manager = RiskManager([MaxQuantityRule(_CONFIG)], _CONFIG)
        decision = await manager.validate(_trade_request(quantity=500), _context())
        assert decision.status.value == "REJECTED"
        assert decision.rule == "Maximum Quantity"

    async def test_a_rejected_trade_is_recorded_as_a_violation(self):
        manager = RiskManager([MaxQuantityRule(_CONFIG)], _CONFIG)
        await manager.validate(_trade_request(quantity=500), _context())
        assert len(manager.get_violations()) == 1


class TestConstruction:
    def test_requires_at_least_one_rule(self):
        with pytest.raises(ValueError, match="at least one RiskRule"):
            RiskManager([], _CONFIG)
