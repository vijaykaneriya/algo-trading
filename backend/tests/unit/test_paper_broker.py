"""
tests/unit/test_paper_broker.py

New baseline smoke test file for PaperBroker — none existed before this
step (Paper Trading Readiness). Not exhaustive coverage of every
brokerage/margin edge case — genuine smoke coverage of the primary paths:
rejection before start(), a real simulated BUY fill, and a real trade
record on close.
"""

from datetime import UTC, datetime

from src.domain.entities.order import OrderRequest, OrderSide, OrderStatus, OrderType
from src.domain.entities.position import PositionStatus
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.risk_config import RiskConfig

_BROKER_CONFIG = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)


def _buy_request(symbol: str = "NIFTY24JAN25000CE") -> OrderRequest:
    return OrderRequest(
        symbol=symbol, side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=50,
        strategy_name="MyStrategy", reference_price=100.0,
    )


class TestOrderRejectionBeforeStart:
    async def test_place_order_before_start_is_rejected(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        order = await broker.place_order(_buy_request())
        assert order.status == OrderStatus.REJECTED
        assert "not active" in order.rejection_reason.lower()


class TestRealFill:
    async def test_a_market_buy_order_fills_and_opens_a_position(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        await broker.start()

        order = await broker.place_order(_buy_request())

        assert order.status == OrderStatus.FILLED
        assert order.filled_price == 100.0
        positions = await broker.get_open_positions()
        assert len(positions) == 1
        assert positions[0].symbol == "NIFTY24JAN25000CE"
        assert positions[0].status == PositionStatus.OPEN

    async def test_order_status_is_queryable_afterward(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        await broker.start()
        await broker.place_order(_buy_request())

        orders = await broker.get_orders()
        assert len(orders) == 1
        assert orders[0].status == OrderStatus.FILLED

    async def test_closing_a_position_records_a_trade(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        await broker.start()
        await broker.place_order(_buy_request())

        sell_request = OrderRequest(
            symbol="NIFTY24JAN25000CE", side=OrderSide.SELL, order_type=OrderType.MARKET, quantity=50,
            strategy_name="MyStrategy", reference_price=110.0,
        )
        order = await broker.place_order(sell_request)

        assert order.status == OrderStatus.FILLED
        trades = await broker.get_trades()
        assert len(trades) == 1
        assert trades[0].symbol == "NIFTY24JAN25000CE"

        positions = await broker.get_open_positions()
        assert positions == []


class TestWallet:
    async def test_wallet_reflects_brokerage_after_a_fill(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        await broker.start()
        await broker.place_order(_buy_request())

        wallet = await broker.get_wallet()
        assert wallet.net_worth < _BROKER_CONFIG.initial_capital  # brokerage charged, position now holds some capital
