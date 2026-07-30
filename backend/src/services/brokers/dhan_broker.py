"""
services/brokers/dhan_broker.py

DhanBroker — implements IBroker against Dhan's real Trading API. This is
what TRADING_MODE=LIVE constructs (see api/dependencies/broker.py); it is
never imported by TradingEngine, RiskManager, or any route outside the
broker composition root — everything downstream still only ever sees
IBroker.

SAFETY MODEL — read this before touching dry_run or the DI wiring:
  Two independent gates must BOTH be open before a real order reaches
  Dhan: TRADING_MODE=LIVE selects DhanBroker at all, and dry_run=False
  (config: DHAN_BROKER_DRY_RUN) actually lets place_order() call Dhan
  instead of just validating and logging what it would have sent.
  dry_run defaults to True. Emergency stop is a third, independent kill
  switch checked on every order regardless of dry_run. None of PAPER vs
  LIVE, dry_run, or emergency_stop live anywhere near TradingEngine —
  they are entirely this class's own concern, which is exactly what
  keeps "TradingEngine only knows IBroker" true.

Why does DhanBroker own its own DhanHttpClient instead of sharing the one
in app.state (built during the FastAPI lifespan)?
  The broker registry (api/dependencies/broker.py) is a module-level
  singleton built at IMPORT time — before the lifespan has run, before
  app.state.dhan_client exists. Rather than couple broker construction to
  request-time state, DhanBroker manages its own client's lifecycle via
  IBroker.start()/stop(), which is exactly what those hooks are for. The
  client is constructed but not started until start() is called, so
  building a DhanBroker instance never touches the network by itself.

Retry policy: only GET calls (positions, funds, orders, order status) are
retried — see _get_with_retry. place_order/modify_order/cancel_order are
never retried automatically: a network timeout on a mutating call doesn't
tell you whether Dhan received and processed it before the response was
lost, and retrying blind risks sending the same order twice. Those
failures surface directly, loudly, with the correlationId logged so a
human can check Dhan's own order book before deciding what to do.
"""

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone

from loguru import logger

from src.domain.entities.order import Order, OrderRequest, OrderSide, OrderStatus, OrderType
from src.domain.entities.position import ExitReason, OptionType, Position, PositionStatus
from src.domain.entities.trade import Trade
from src.domain.entities.wallet import WalletSnapshot
from src.domain.interfaces.broker import IBroker
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.exceptions import (
    DhanAPIError,
    DhanAuthError,
    DhanNetworkError,
    DhanRateLimitError,
    DhanServerError,
)
from src.api.v1.schemas.dhan import ModifyOrderRequest as DhanModifyOrderRequest
from src.api.v1.schemas.dhan import PlaceOrderRequest as DhanPlaceOrderRequest
from src.services.dhan_service import DhanService

_IST_OFFSET = timedelta(hours=5, minutes=30)  # NSE is IST-based, no DST

_DHAN_STATUS_MAP: dict[str, OrderStatus] = {
    "TRANSIT": OrderStatus.PENDING,
    "PENDING": OrderStatus.PENDING,
    "OPEN": OrderStatus.OPEN,
    "CONFIRM": OrderStatus.OPEN,
    "PART_TRADED": OrderStatus.PARTIALLY_FILLED,
    "TRADED": OrderStatus.FILLED,
    "REJECTED": OrderStatus.REJECTED,
    "CANCELLED": OrderStatus.CANCELLED,
    "EXPIRED": OrderStatus.CANCELLED,
}


def _ist_time(dt: datetime) -> time:
    return (dt.astimezone(timezone.utc) + _IST_OFFSET).time()


@dataclass(frozen=True)
class DhanBrokerConfig:
    """Immutable configuration for DhanBroker. Built from Settings in the DI layer."""

    client_id: str
    access_token: str
    base_url: str
    timeout: float
    dry_run: bool
    product_type: str
    max_order_quantity: int
    get_retry_max_attempts: int
    market_open_time: time = time(9, 15)
    market_close_time: time = time(15, 30)
    duplicate_order_window_seconds: float = 5.0


@dataclass
class _PositionMeta:
    """Strategy-level fields Dhan's own position API doesn't carry — tracked locally."""

    strategy_name: str
    option_type: OptionType | None
    expiry: str | None
    strike_price: float | None
    quantity: int
    entry_price: float
    entry_time: datetime
    current_price: float
    stop_loss_price: float
    target_price: float
    trailing_stop_percent: float
    highest_price_since_entry: float


class DhanBroker(IBroker):
    """Live execution against Dhan's Trading API. See module docstring for the safety model."""

    def __init__(self, config: DhanBrokerConfig) -> None:
        self._config = config
        self._client = DhanHttpClient(
            DhanConfig(
                client_id=config.client_id,
                access_token=config.access_token,
                base_url=config.base_url,
                timeout=config.timeout,
            )
        )
        self._service = DhanService(self._client)
        self._is_connected = False
        self._emergency_stop = False
        self._local_meta: dict[str, _PositionMeta] = {}
        self._orders: list[Order] = []
        self._trades: list[Trade] = []
        self._recent_orders: dict[tuple[str, str, int], datetime] = {}
        self._session_starting_balance: float | None = None

    # ── Session lifecycle ────────────────────────────────────────

    async def start(self) -> None:
        if self._is_connected:
            logger.info("DhanBroker: already connected")
            return
        await self._client.start()
        try:
            profile = await self._service.get_profile()
        except (DhanAPIError, DhanNetworkError):
            await self._client.stop()
            raise
        self._is_connected = True
        try:
            funds = await self._service.get_fund_limit()
            self._session_starting_balance = funds.availabelBalance
        except (DhanAPIError, DhanNetworkError) as exc:
            logger.warning(f"DhanBroker: connected, but could not fetch opening balance: {exc}")
        logger.info(
            f"DhanBroker: connected | dhanClientId={profile.dhanClientId} "
            f"tokenValidity={profile.tokenValidity} dry_run={self._config.dry_run}"
        )

    async def stop(self) -> None:
        if not self._is_connected:
            logger.info("DhanBroker: already disconnected")
            return
        for symbol in list(self._local_meta.keys()):
            try:
                await self._square_off(symbol, ExitReason.MARKET_CLOSE)
            except Exception as exc:
                logger.error(f"DhanBroker: failed to square off '{symbol}' during stop(): {exc}")
        await self._client.stop()
        self._is_connected = False
        logger.info("DhanBroker: disconnected")

    async def reset(self) -> None:
        """
        Clears ONLY this instance's local bookkeeping (position metadata,
        order/trade cache, duplicate-order window) — never touches real
        Dhan positions, orders, or money. "Reset" cannot mean "restore
        initial capital" for a real account the way it does for
        PaperBroker; pretending otherwise would be actively misleading.
        """
        logger.warning(
            "DhanBroker: reset() called — clearing LOCAL session state only. "
            "Real Dhan positions/orders/funds are untouched."
        )
        self._local_meta.clear()
        self._orders.clear()
        self._trades.clear()
        self._recent_orders.clear()

    def enable_emergency_stop(self) -> None:
        self._emergency_stop = True
        logger.warning("DhanBroker: EMERGENCY STOP ENABLED — all new orders will be rejected")

    def disable_emergency_stop(self) -> None:
        self._emergency_stop = False
        logger.warning("DhanBroker: emergency stop disabled")

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    @property
    def emergency_stop_active(self) -> bool:
        return self._emergency_stop

    @property
    def dry_run(self) -> bool:
        return self._config.dry_run

    # ── Orders ────────────────────────────────────────────────────

    async def place_order(self, request: OrderRequest) -> Order:
        order = Order(
            order_id=_new_local_id(),
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            quantity=request.quantity,
            strategy_name=request.strategy_name,
            status=OrderStatus.PENDING,
            created_at=datetime.now(timezone.utc),
            limit_price=request.limit_price,
        )

        rejection = self._validate_order(request)
        if rejection is not None:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = rejection
            self._orders.append(order)
            logger.warning(f"DhanBroker: order rejected | symbol={request.symbol} reason={rejection}")
            return order

        correlation_id = f"ALGO{uuid.uuid4().hex[:20]}"

        if self._config.dry_run:
            logger.info(
                f"DhanBroker: DRY RUN — order validated but NOT sent to Dhan | "
                f"symbol={request.symbol} side={request.side.value} qty={request.quantity} "
                f"correlationId={correlation_id}"
            )
            self._orders.append(order)
            self._record_signature(request)
            return order

        dhan_request = DhanPlaceOrderRequest(
            dhanClientId=self._config.client_id,
            correlationId=correlation_id,
            transactionType=request.side.value,
            # Step 12 (Order Execution Engine): exchangeSegment/productType now
            # come from the request when the caller supplies them (OrderRequest
            # gained exchange/product_type fields), falling back to this
            # broker's own prior defaults exactly as before when it doesn't —
            # zero behavior change for any existing caller that never set them.
            exchangeSegment=request.exchange or "NSE_EQ",  # instrument-master resolution is a future step; see Step 5's notes
            productType=request.product_type or self._config.product_type,
            orderType=request.order_type.value,
            securityId=request.symbol,
            quantity=request.quantity,
            price=request.limit_price or 0.0,
            # STOP_LOSS/STOP_LOSS_MARKET need triggerPrice; Dhan's own schema
            # already supports it (defaults to 0.0, i.e. unset, exactly as
            # before Step 12 for MARKET/LIMIT orders that never set it).
            triggerPrice=request.trigger_price or 0.0,
        )

        try:
            ack = await self._service.place_order(dhan_request)
        except DhanAuthError as exc:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = f"Authentication failed: {exc}"
            logger.error(f"DhanBroker: order REJECTED (auth) | correlationId={correlation_id} error={exc}")
        except DhanRateLimitError as exc:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = f"Rate limited: {exc}"
            logger.error(f"DhanBroker: order REJECTED (rate limit) | correlationId={correlation_id} error={exc}")
        except (DhanServerError, DhanNetworkError) as exc:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = (
                f"Network/server error — ORDER STATUS UNKNOWN, verify manually in Dhan "
                f"before retrying (correlationId={correlation_id}): {exc}"
            )
            logger.error(
                f"DhanBroker: order status UNKNOWN after network/server error | "
                f"correlationId={correlation_id} symbol={request.symbol} error={exc} — NOT auto-retried"
            )
        except DhanAPIError as exc:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = f"Order rejected by Dhan: {exc}"
            logger.warning(f"DhanBroker: order REJECTED by Dhan | correlationId={correlation_id} error={exc}")
        else:
            order.order_id = ack.orderId
            order.status = _DHAN_STATUS_MAP.get(ack.orderStatus, OrderStatus.PENDING)
            logger.info(
                f"DhanBroker: order submitted | orderId={ack.orderId} status={ack.orderStatus} "
                f"correlationId={correlation_id} symbol={request.symbol}"
            )
            if request.side is OrderSide.BUY and order.status in (
                OrderStatus.PENDING,
                OrderStatus.OPEN,
                OrderStatus.FILLED,
            ):
                self._open_local_position(request, order)
            elif request.side is OrderSide.SELL:
                self._local_meta.pop(request.symbol, None)

        self._orders.append(order)
        self._record_signature(request)
        return order

    def _validate_order(self, request: OrderRequest) -> str | None:
        if not self._is_connected:
            return "Broker is not connected. Call start() / POST /broker/live/connect first."
        if self._emergency_stop:
            return "Emergency stop is active — all new orders are blocked"
        if not request.symbol:
            return "Symbol is required"
        if request.quantity <= 0:
            return f"Quantity must be positive, got {request.quantity}"
        if request.quantity > self._config.max_order_quantity:
            return f"Quantity {request.quantity} exceeds maximum order quantity {self._config.max_order_quantity}"

        current_time = _ist_time(datetime.now(timezone.utc))
        if not (self._config.market_open_time <= current_time <= self._config.market_close_time):
            return (
                f"Outside market hours ({self._config.market_open_time}-"
                f"{self._config.market_close_time} IST), current time {current_time}"
            )

        is_open = request.symbol in self._local_meta
        if request.side is OrderSide.BUY and is_open:
            return f"Position already open for '{request.symbol}' — only one open position per symbol is supported"
        if request.side is OrderSide.SELL and not is_open:
            return f"No locally-tracked open position for '{request.symbol}' to sell"

        signature = (request.symbol, request.side.value, request.quantity)
        last_seen = self._recent_orders.get(signature)
        if last_seen is not None:
            window = timedelta(seconds=self._config.duplicate_order_window_seconds)
            if datetime.now(timezone.utc) - last_seen < window:
                return (
                    f"Duplicate order suppressed — identical order (symbol, side, quantity) "
                    f"submitted within the last {self._config.duplicate_order_window_seconds}s"
                )

        return None

    def _record_signature(self, request: OrderRequest) -> None:
        signature = (request.symbol, request.side.value, request.quantity)
        self._recent_orders[signature] = datetime.now(timezone.utc)

    def _open_local_position(self, request: OrderRequest, order: Order) -> None:
        fill_price = order.filled_price or request.reference_price
        stop_loss_percent = request.stop_loss_percent or 20.0
        target_percent = request.target_percent or 40.0
        trailing_percent = request.trailing_stop_percent or 0.0
        self._local_meta[request.symbol] = _PositionMeta(
            strategy_name=request.strategy_name,
            option_type=request.option_type,
            expiry=request.expiry,
            strike_price=request.strike_price,
            quantity=request.quantity,
            entry_price=fill_price,
            entry_time=order.created_at,
            current_price=fill_price,
            stop_loss_price=fill_price * (1 - stop_loss_percent / 100),
            target_price=fill_price * (1 + target_percent / 100),
            trailing_stop_percent=trailing_percent,
            highest_price_since_entry=fill_price,
        )

    async def close_position(self, symbol: str, price: float, reason: ExitReason) -> Trade:
        if symbol not in self._local_meta:
            raise ValueError(f"No locally-tracked open position for '{symbol}'")
        return await self._square_off(symbol, reason, price=price)

    async def update_market_price(self, symbol: str, price: float) -> list[Trade]:
        meta = self._local_meta.get(symbol)
        if meta is None:
            return []

        meta.current_price = price
        meta.highest_price_since_entry = max(meta.highest_price_since_entry, price)

        if price >= meta.target_price:
            return [await self._square_off(symbol, ExitReason.TARGET, price=price)]

        trailing_price = None
        if meta.trailing_stop_percent > 0 and meta.highest_price_since_entry > meta.entry_price:
            trailing_price = meta.highest_price_since_entry * (1 - meta.trailing_stop_percent / 100)
        effective_stop = max(meta.stop_loss_price, trailing_price or meta.stop_loss_price)

        if price <= effective_stop:
            reason = ExitReason.TRAILING_STOP if trailing_price and effective_stop > meta.stop_loss_price else ExitReason.STOP_LOSS
            return [await self._square_off(symbol, reason, price=price)]

        return []

    async def _square_off(self, symbol: str, reason: ExitReason, price: float | None = None) -> Trade:
        """Places a real opposite-side MARKET order to close a locally-tracked position (gated by dry_run/emergency_stop like any other order)."""
        meta = self._local_meta[symbol]
        exit_price = price if price is not None else meta.current_price

        request = OrderRequest(
            symbol=symbol,
            side=OrderSide.SELL,
            order_type=OrderType.MARKET,
            quantity=meta.quantity,
            strategy_name=meta.strategy_name,
            reference_price=exit_price,
        )
        await self.place_order(request)  # goes through the same validate -> (dry_run | real) -> log pipeline

        gross_pnl = (exit_price - meta.entry_price) * meta.quantity
        trade = Trade(
            trade_id=_new_local_id(),
            symbol=symbol,
            strategy_name=meta.strategy_name,
            option_type=meta.option_type,
            quantity=meta.quantity,
            entry_price=meta.entry_price,
            exit_price=exit_price,
            entry_time=meta.entry_time,
            exit_time=datetime.now(timezone.utc),
            exit_reason=reason,
            gross_pnl=gross_pnl,
            charges=0.0,  # real brokerage isn't exposed by this API surface — see get_wallet() note
        )
        self._trades.append(trade)
        self._local_meta.pop(symbol, None)
        logger.info(f"DhanBroker: squared off | symbol={symbol} reason={reason.value} exit_price={exit_price} gross_pnl={gross_pnl:.2f}")
        return trade

    async def get_orders(self) -> list[Order]:
        try:
            items = await self._get_with_retry(self._service.get_orders)
        except (DhanAPIError, DhanNetworkError) as exc:
            logger.error(f"DhanBroker: get_orders failed, returning local cache | {exc}")
            return list(self._orders)
        return [
            Order(
                order_id=item.orderId,
                symbol=item.securityId,
                side=OrderSide(item.transactionType) if item.transactionType in ("BUY", "SELL") else OrderSide.BUY,
                order_type=OrderType.MARKET if item.orderType == "MARKET" else OrderType.LIMIT,
                quantity=int(item.quantity),
                strategy_name="",
                status=_DHAN_STATUS_MAP.get(item.orderStatus, OrderStatus.PENDING),
                created_at=datetime.now(timezone.utc),
                filled_price=item.averageTradedPrice,
                filled_quantity=int(item.filledQty) if item.filledQty is not None else None,
                rejection_reason=item.omsErrorDescription,
            )
            for item in items
        ]

    async def get_open_positions(self) -> list[Position]:
        try:
            items = await self._get_with_retry(self._service.get_positions)
        except (DhanAPIError, DhanNetworkError) as exc:
            logger.error(f"DhanBroker: get_open_positions failed | {exc}")
            return []

        positions = []
        for item in items:
            if item.netQty == 0:
                continue
            meta = self._local_meta.get(item.tradingSymbol)
            positions.append(
                Position(
                    symbol=item.tradingSymbol,
                    strategy_name=meta.strategy_name if meta else "",
                    option_type=meta.option_type if meta else None,
                    expiry=meta.expiry if meta else None,
                    strike_price=meta.strike_price if meta else None,
                    quantity=int(abs(item.netQty)),
                    entry_price=meta.entry_price if meta else item.costPrice,
                    current_price=meta.current_price if meta else item.costPrice,
                    average_price=item.costPrice,
                    entry_time=meta.entry_time if meta else datetime.now(timezone.utc),
                    status=PositionStatus.OPEN,
                    stop_loss_price=meta.stop_loss_price if meta else 0.0,
                    target_price=meta.target_price if meta else 0.0,
                    trailing_stop_percent=meta.trailing_stop_percent if meta else 0.0,
                    highest_price_since_entry=meta.highest_price_since_entry if meta else item.costPrice,
                )
            )
        return positions

    async def get_trades(self) -> list[Trade]:
        """Round-trips closed via THIS broker instance this session — see module docstring."""
        return list(self._trades)

    async def get_wallet(self) -> WalletSnapshot:
        try:
            funds = await self._get_with_retry(self._service.get_fund_limit)
        except (DhanAPIError, DhanNetworkError) as exc:
            logger.error(f"DhanBroker: get_wallet failed to fetch funds | {exc}")
            raise

        unrealised_profit = sum((m.current_price - m.entry_price) for m in self._local_meta.values())
        realised_profit = sum(t.gross_pnl for t in self._trades)
        current_balance = funds.availabelBalance
        initial_capital = self._session_starting_balance or current_balance

        return WalletSnapshot(
            initial_capital=initial_capital,
            current_balance=current_balance,
            available_margin=funds.availabelBalance,
            blocked_margin=funds.utilizedAmount,
            realised_profit=realised_profit,
            unrealised_profit=unrealised_profit,
            total_charges=0.0,  # not exposed by GET /v2/fundlimit — would need Dhan's ledger/contract-note API
            net_worth=current_balance + unrealised_profit,
        )

    # ── Retry (GET calls only — see module docstring) ──────────────

    async def _get_with_retry(self, coro_factory):
        last_error: Exception | None = None
        for attempt in range(1, self._config.get_retry_max_attempts + 1):
            try:
                return await coro_factory()
            except (DhanNetworkError, DhanServerError) as exc:
                last_error = exc
                if attempt == self._config.get_retry_max_attempts:
                    raise
                delay = min(1.0 * (2 ** (attempt - 1)), 10.0)
                logger.warning(f"DhanBroker: GET call failed (attempt {attempt}/{self._config.get_retry_max_attempts}), retrying in {delay:.1f}s | {exc}")
                await asyncio.sleep(delay)
        raise last_error  # pragma: no cover


def _new_local_id() -> str:
    return f"LOCAL-{uuid.uuid4().hex[:12]}"
