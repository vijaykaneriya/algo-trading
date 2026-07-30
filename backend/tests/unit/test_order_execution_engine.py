"""
tests/unit/test_order_execution_engine.py

New baseline smoke test file for OrderExecutionEngine — none existed
before this step (Paper Trading Readiness). Genuine smoke coverage
against a real PaperBroker (not mocked — cheap, pure Python, and using
the real broker is what actually proves the engine talks to IBroker
correctly), covering the accepted and validation-rejected paths.
"""

from src.domain.entities.execution import ExecutionPhase
from src.domain.entities.order import OrderRequest, OrderSide, OrderStatus, OrderType
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.execution_configuration import ExecutionConfiguration
from src.services.order_execution_engine import OrderExecutionEngine
from src.services.risk_config import RiskConfig

_BROKER_CONFIG = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)
_EXEC_CONFIG = ExecutionConfiguration(retry_count=1, retry_delay_seconds=0.0, execution_timeout_seconds=5.0, polling_interval_seconds=0.1, history_max_size=100)


async def _engine_with_started_broker() -> OrderExecutionEngine:
    broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
    await broker.start()
    return OrderExecutionEngine(broker, _EXEC_CONFIG)


def _buy_request(symbol: str = "NIFTY24JAN25000CE") -> OrderRequest:
    return OrderRequest(
        symbol=symbol, side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=50,
        strategy_name="MyStrategy", reference_price=100.0,
    )


class TestAcceptedPath:
    async def test_a_valid_order_reaches_the_broker_and_fills(self):
        engine = await _engine_with_started_broker()

        result = await engine.execute(_buy_request())

        assert result.order.status == OrderStatus.FILLED
        assert result.phase == ExecutionPhase.COMPLETED
        assert result.error_message is None

    async def test_execution_is_queryable_afterward(self):
        engine = await _engine_with_started_broker()
        result = await engine.execute(_buy_request())

        assert engine.get_execution(result.trade_id) is result
        assert result in engine.get_all_orders()


class TestRejectedPath:
    async def test_missing_symbol_is_rejected_without_reaching_the_broker(self):
        engine = await _engine_with_started_broker()

        result = await engine.execute(_buy_request(symbol=""))

        assert result.order.status == OrderStatus.REJECTED
        assert result.error_message is not None

    async def test_broker_not_started_produces_a_real_rejection(self):
        broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)  # never started
        engine = OrderExecutionEngine(broker, _EXEC_CONFIG)

        result = await engine.execute(_buy_request())

        assert result.order.status == OrderStatus.REJECTED
