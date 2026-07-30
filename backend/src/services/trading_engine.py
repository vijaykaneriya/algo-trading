"""
services/trading_engine.py

TradingEngine — the bridge between SignalEngine's output and an IBroker.

TradingEngine talks to `self._broker: IBroker` ONLY — never PaperBroker,
never a future DhanBroker by name. That single line is what makes "the
Strategy Engine must never know whether it's trading in Paper Mode or
Live Mode" true: this class has no branch, no import, no string anywhere
that mentions "paper" or "Dhan". Which concrete broker it's holding is
decided once, outside this class, at the DI composition root.

Order sizing/SL/target here are read from RiskConfig as PERCENTAGES and
passed straight through in OrderRequest — the broker (not TradingEngine)
converts them to absolute prices once it knows the real fill price. That
keeps risk *defaults* here, while risk *enforcement* (can this trade even
be placed) lives in the broker, matching how a real broker also rejects
orders that violate its own margin/risk rules server-side regardless of
what the trading client intended.
"""

from loguru import logger

from src.domain.entities.order import OrderRequest, OrderSide, OrderStatus, OrderType
from src.domain.entities.position import ExitReason, OptionType
from src.domain.entities.signal import SignalType, StrategyResult
from src.domain.entities.trade import Trade
from src.domain.interfaces.broker import IBroker
from src.services.risk_config import RiskConfig

_SIGNAL_TO_OPTION_TYPE = {
    SignalType.BUY_CALL: OptionType.CALL,
    SignalType.BUY_PUT: OptionType.PUT,
}


class TradingEngine:
    """Turns SignalEngine output into broker orders, via IBroker only."""

    def __init__(self, broker: IBroker, risk: RiskConfig) -> None:
        self._broker = broker
        self._risk = risk

    async def on_signal(self, result: StrategyResult, current_price: float):
        """
        Act on one StrategyResult. Returns the Order placed, or None if the
        signal was HOLD (no order was ever attempted — nothing to reject).
        A non-HOLD signal that the broker rejects still returns that
        REJECTED Order, so callers can see why.
        """
        signal = result.signal
        if signal.signal_type is SignalType.HOLD:
            return None

        option_type = _SIGNAL_TO_OPTION_TYPE[signal.signal_type]
        request = OrderRequest(
            symbol=signal.symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=self._risk.default_quantity,
            strategy_name=result.strategy_name,
            reference_price=current_price,
            option_type=option_type,
            stop_loss_percent=self._risk.default_stop_loss_percent,
            target_percent=self._risk.default_target_percent,
            trailing_stop_percent=self._risk.default_trailing_stop_percent,
        )
        order = await self._broker.place_order(request)

        if order.status is OrderStatus.REJECTED:
            logger.warning(f"TradingEngine: order rejected for signal | symbol={signal.symbol} reason={order.rejection_reason}")
        else:
            logger.info(f"TradingEngine: order placed from signal | symbol={signal.symbol} signal={signal.signal_type.value}")

        return order

    async def on_price_update(self, symbol: str, price: float) -> list[Trade]:
        """Forward a live price tick to the broker; returns any trades it auto-closed."""
        return await self._broker.update_market_price(symbol, price)

    async def close_position_manually(self, symbol: str, price: float):
        """Explicit manual exit, e.g. from a REST call — still goes through IBroker only."""
        return await self._broker.close_position(symbol, price, ExitReason.MANUAL)
