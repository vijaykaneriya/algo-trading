"""
services/brokers/paper_broker.py

PaperBroker — a virtual broker account that behaves like a real one:
real validation, real (simulated) fills, real P&L, real brokerage — the
only thing that's fake is that no order ever reaches an exchange.

Why derive blocked_margin/unrealised_profit instead of tracking them as
mutable counters?
  Two running totals (_realised_pnl, _total_charges) plus the position
  list is the complete, minimal state. Everything else in WalletSnapshot
  is computed from those on every get_wallet() call. Incrementally
  tracking "available margin" as a separate mutable field alongside
  "blocked margin" invites the two to drift out of sync after a bug in
  one code path; deriving them both from the same position list every
  time makes that class of bug structurally impossible.

Why does place_order() never raise for ordinary rejections?
  "Insufficient capital," "duplicate position," "risk limit exceeded" are
  everyday outcomes a real broker also returns as a rejected order, not
  as an HTTP error — modeling them as a normal Order(status=REJECTED)
  return value is what makes PaperBroker and a future DhanBroker behave
  identically from TradingEngine's point of view.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.order import Order, OrderRequest, OrderSide, OrderStatus, OrderType
from src.domain.entities.position import ExitReason, Position, PositionStatus
from src.domain.entities.trade import Trade
from src.domain.entities.wallet import WalletSnapshot
from src.domain.interfaces.broker import IBroker
from src.services.risk_config import RiskConfig


@dataclass(frozen=True)
class BrokerConfig:
    """Immutable configuration for PaperBroker. Built from Settings in the DI layer."""

    initial_capital: float
    brokerage_per_order: float


class PaperBroker(IBroker):
    """In-memory virtual broker: wallet, positions, orders, and trade book."""

    def __init__(self, config: BrokerConfig, risk: RiskConfig) -> None:
        self._config = config
        self._risk = risk
        self._is_active = False
        self._positions: dict[str, Position] = {}
        self._orders: list[Order] = []
        self._trades: list[Trade] = []
        self._realised_pnl = 0.0
        self._total_charges = 0.0

    # ── Session lifecycle ────────────────────────────────────────

    @property
    def is_connected(self) -> bool:
        return self._is_active

    async def start(self) -> None:
        if self._is_active:
            logger.info("PaperBroker: already active")
            return
        self._is_active = True
        logger.info(f"PaperBroker: started | initial_capital={self._config.initial_capital}")

    async def stop(self) -> None:
        if not self._is_active:
            logger.info("PaperBroker: already stopped")
            return
        open_symbols = [s for s, p in self._positions.items() if p.status is PositionStatus.OPEN]
        for symbol in open_symbols:
            position = self._positions[symbol]
            trade = self._close_position(position, position.current_price, ExitReason.MARKET_CLOSE)
            logger.info(f"PaperBroker: force-closed {symbol} on stop() | net_pnl={trade.net_pnl:.2f}")
        self._is_active = False
        logger.info(f"PaperBroker: stopped | force-closed {len(open_symbols)} open position(s)")

    async def reset(self) -> None:
        self._is_active = False
        self._positions.clear()
        self._orders.clear()
        self._trades.clear()
        self._realised_pnl = 0.0
        self._total_charges = 0.0
        logger.info(f"PaperBroker: reset | balance restored to {self._config.initial_capital}")

    # ── Orders ────────────────────────────────────────────────────

    async def place_order(self, request: OrderRequest) -> Order:
        order = Order(
            order_id=_new_id("ORD"),
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            quantity=request.quantity,
            strategy_name=request.strategy_name,
            status=OrderStatus.PENDING,
            created_at=datetime.now(timezone.utc),
            limit_price=request.limit_price,
        )

        rejection = await self._validate(request)
        if rejection is not None:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = rejection
            self._orders.append(order)
            logger.warning(f"PaperBroker: order rejected | symbol={request.symbol} side={request.side.value} reason={rejection}")
            return order

        if request.order_type is OrderType.LIMIT:
            # Architecture-ready, not fill-ready: LIMIT orders are accepted
            # and stored as PENDING, but nothing in this step checks price
            # updates against limit_price to fill them. MARKET is the only
            # order type that actually executes today.
            self._orders.append(order)
            logger.info(f"PaperBroker: LIMIT order accepted as PENDING (fill logic not implemented yet) | {order.order_id}")
            return order

        if request.side is OrderSide.BUY:
            self._fill_buy(order, request)
        else:
            self._fill_sell(order, request)

        self._orders.append(order)
        return order

    def _fill_buy(self, order: Order, request: OrderRequest) -> None:
        fill_price = request.reference_price
        stop_loss_percent = request.stop_loss_percent or self._risk.default_stop_loss_percent
        target_percent = request.target_percent or self._risk.default_target_percent
        trailing_percent = request.trailing_stop_percent or self._risk.default_trailing_stop_percent

        position = Position(
            symbol=request.symbol,
            strategy_name=request.strategy_name,
            option_type=request.option_type,
            expiry=request.expiry,
            strike_price=request.strike_price,
            quantity=request.quantity,
            entry_price=fill_price,
            current_price=fill_price,
            average_price=fill_price,
            entry_time=order.created_at,
            status=PositionStatus.OPEN,
            stop_loss_price=fill_price * (1 - stop_loss_percent / 100),
            target_price=fill_price * (1 + target_percent / 100),
            trailing_stop_percent=trailing_percent,
            highest_price_since_entry=fill_price,
            security_id=request.security_id,
            exchange_segment=request.exchange,
        )
        self._positions[request.symbol] = position
        self._total_charges += self._config.brokerage_per_order

        order.status = OrderStatus.FILLED
        order.filled_price = fill_price
        order.filled_at = order.created_at
        logger.info(
            f"PaperBroker: BUY filled | symbol={request.symbol} qty={request.quantity} "
            f"price={fill_price} target={position.target_price:.2f} stop_loss={position.stop_loss_price:.2f}"
        )

    def _fill_sell(self, order: Order, request: OrderRequest) -> None:
        position = self._positions[request.symbol]  # validated to exist and be OPEN by _validate()
        trade = self._close_position(position, request.reference_price, ExitReason.MANUAL)
        order.status = OrderStatus.FILLED
        order.filled_price = request.reference_price
        order.filled_at = order.created_at
        logger.info(f"PaperBroker: SELL filled (manual close) | symbol={request.symbol} net_pnl={trade.net_pnl:.2f}")

    async def _validate(self, request: OrderRequest) -> str | None:
        """Returns a rejection reason, or None if the order is valid."""
        if not self._is_active:
            return "Broker is not active. Call start() first."
        if request.quantity <= 0:
            return f"Quantity must be positive, got {request.quantity}"

        existing = self._positions.get(request.symbol)
        is_open = existing is not None and existing.status is PositionStatus.OPEN

        if request.side is OrderSide.SELL:
            if not is_open:
                return f"No open position for '{request.symbol}' to sell"
            return None

        # BUY (opening a new position)
        if is_open:
            return f"Position already open for '{request.symbol}' — only one open position per symbol is supported"

        open_count = sum(1 for p in self._positions.values() if p.status is PositionStatus.OPEN)
        if open_count >= self._risk.max_open_trades:
            return f"Maximum open trades reached ({self._risk.max_open_trades})"

        if self._realised_pnl <= -self._risk.max_daily_loss:
            return f"Maximum daily loss reached ({self._risk.max_daily_loss}) — trading halted for today"

        wallet = await self.get_wallet()
        cost = request.reference_price * request.quantity
        if cost + self._config.brokerage_per_order > wallet.available_margin:
            return (
                f"Insufficient capital: need {cost + self._config.brokerage_per_order:.2f}, "
                f"available {wallet.available_margin:.2f}"
            )

        stop_loss_percent = request.stop_loss_percent or self._risk.default_stop_loss_percent
        risk_amount = request.reference_price * (stop_loss_percent / 100) * request.quantity
        max_risk = wallet.net_worth * (self._risk.max_risk_per_trade_percent / 100)
        if risk_amount > max_risk:
            return (
                f"Exceeds max risk per trade: {risk_amount:.2f} > "
                f"{max_risk:.2f} ({self._risk.max_risk_per_trade_percent}% of net worth)"
            )

        return None

    # ── Position management ──────────────────────────────────────

    async def close_position(self, symbol: str, price: float, reason: ExitReason) -> Trade:
        position = self._positions.get(symbol)
        if position is None or position.status is not PositionStatus.OPEN:
            raise ValueError(f"No open position for '{symbol}'")
        return self._close_position(position, price, reason)

    def _close_position(self, position: Position, exit_price: float, reason: ExitReason) -> Trade:
        position.status = PositionStatus.CLOSED
        position.exit_price = exit_price
        position.exit_time = datetime.now(timezone.utc)
        position.exit_reason = reason

        gross_pnl = (exit_price - position.entry_price) * position.quantity
        self._realised_pnl += gross_pnl
        self._total_charges += self._config.brokerage_per_order

        trade = Trade(
            trade_id=_new_id("TRD"),
            symbol=position.symbol,
            strategy_name=position.strategy_name,
            option_type=position.option_type,
            quantity=position.quantity,
            entry_price=position.entry_price,
            exit_price=exit_price,
            entry_time=position.entry_time,
            exit_time=position.exit_time,
            exit_reason=reason,
            gross_pnl=gross_pnl,
            charges=2 * self._config.brokerage_per_order,  # entry leg + this exit leg
        )
        self._trades.append(trade)
        logger.info(
            f"PaperBroker: position closed | symbol={position.symbol} reason={reason.value} "
            f"exit_price={exit_price} gross_pnl={gross_pnl:.2f} net_pnl={trade.net_pnl:.2f}"
        )
        return trade

    async def update_market_price(self, symbol: str, price: float) -> list[Trade]:
        position = self._positions.get(symbol)
        if position is None or position.status is not PositionStatus.OPEN:
            return []

        position.current_price = price
        position.highest_price_since_entry = max(position.highest_price_since_entry, price)

        if price >= position.target_price:
            logger.info(f"PaperBroker: TARGET hit | symbol={symbol} price={price} target={position.target_price:.2f}")
            return [self._close_position(position, price, ExitReason.TARGET)]

        effective_stop = position.effective_stop_price
        if price <= effective_stop:
            reason = (
                ExitReason.TRAILING_STOP
                if position.trailing_stop_price is not None and effective_stop > position.stop_loss_price
                else ExitReason.STOP_LOSS
            )
            logger.info(f"PaperBroker: {reason.value} hit | symbol={symbol} price={price} stop={effective_stop:.2f}")
            return [self._close_position(position, price, reason)]

        logger.debug(f"PaperBroker: price updated | symbol={symbol} price={price} unrealised_pnl={position.current_pnl:.2f}")
        return []

    # ── Read-only accessors ──────────────────────────────────────

    async def get_wallet(self) -> WalletSnapshot:
        open_positions = [p for p in self._positions.values() if p.status is PositionStatus.OPEN]
        blocked_margin = sum(p.entry_price * p.quantity for p in open_positions)
        unrealised_profit = sum(p.current_pnl for p in open_positions)
        current_balance = self._config.initial_capital + self._realised_pnl - self._total_charges
        available_margin = current_balance - blocked_margin
        net_worth = current_balance + unrealised_profit

        return WalletSnapshot(
            initial_capital=self._config.initial_capital,
            current_balance=current_balance,
            available_margin=available_margin,
            blocked_margin=blocked_margin,
            realised_profit=self._realised_pnl,
            unrealised_profit=unrealised_profit,
            total_charges=self._total_charges,
            net_worth=net_worth,
        )

    async def get_open_positions(self) -> list[Position]:
        return [p for p in self._positions.values() if p.status is PositionStatus.OPEN]

    async def get_orders(self) -> list[Order]:
        return list(self._orders)

    async def get_trades(self) -> list[Trade]:
        return list(self._trades)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"
