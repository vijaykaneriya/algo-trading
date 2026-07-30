"""
domain/entities/order.py

Pure order entities — the vocabulary IBroker speaks in, regardless of
whether the implementation behind it is PaperBroker or DhanBroker.

OrderRequest carries stop-loss/target as PERCENTAGES, not absolute
prices, deliberately: for a MARKET order the fill price isn't known until
the broker actually executes it, so absolute SL/target prices can't be
computed by the caller in advance. The broker converts percent -> price
once it knows the real fill price (see PaperBroker._open_position).

OrderStatus/Order gained OPEN, PARTIALLY_FILLED, and filled_quantity in
Step 12 (DhanBroker) — additive only. PaperBroker only ever produces
PENDING/FILLED/REJECTED and TradingEngine only ever compares against
OrderStatus.REJECTED, so this extension is backward compatible: it's what
makes "a consistent internal Order model regardless of which broker
produced it" literally true, since a real exchange's order lifecycle is
richer than a paper fill's instant PENDING->FILLED transition.

Step 12 (Order Execution Engine) additions, all additive:
  - OrderType gained STOP_LOSS/STOP_LOSS_MARKET — Dhan's own PlaceOrderRequest
    schema already supports these two order types (see api/v1/schemas/dhan.py);
    the domain enum was the actual gap, not the Dhan integration.
  - OrderStatus gained SUBMITTED (sent to broker, awaiting acknowledgement —
    a moment PaperBroker's instant fills collapse but a real order lifecycle
    doesn't), ACCEPTED (a synonym for the pre-existing OPEN going forward,
    added rather than renaming OPEN so DhanBroker's existing _DHAN_STATUS_MAP
    output is still valid — the Order Execution Engine normalizes OPEN to
    ACCEPTED itself, see services/order_execution_engine.py), FAILED (an
    exception occurred submitting the order — distinct from REJECTED, which
    means the broker/exchange itself declined it), and TIMEOUT (OrderMonitor
    gave up waiting for a terminal state — see services/order_monitor.py).
  - OrderRequest gained trade_id (the Risk/Decision-layer correlation ID,
    distinct from Order.order_id which is broker-assigned), exchange,
    product_type, trigger_price (for STOP_LOSS/STOP_LOSS_MARKET), and
    risk_metadata (an opaque passthrough for whatever RiskDecision fields
    a caller wants attached — the Order Execution Engine never reads this
    itself, matching "must not perform risk validation").
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from src.domain.entities.position import OptionType


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_MARKET = "STOP_LOSS_MARKET"


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"              # sent to the broker, awaiting acknowledgement
    OPEN = "OPEN"                        # acknowledged by the exchange, resting, unfilled (legacy — see ACCEPTED)
    ACCEPTED = "ACCEPTED"                # acknowledged by the exchange, resting, unfilled
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"                    # an exception occurred submitting the order (not a broker rejection)
    TIMEOUT = "TIMEOUT"                  # OrderMonitor gave up waiting for a terminal state


@dataclass(frozen=True, slots=True)
class OrderRequest:
    """
    Input to IBroker.place_order().

    `reference_price` is the caller's best-known current market price —
    a paper broker has no exchange of its own to query, and even a real
    broker's MARKET order needs *some* last-traded-price context to reason
    about slippage/margin before submitting. In this system it comes from
    the candle that produced the triggering signal, or from a live tick.
    """

    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    strategy_name: str
    reference_price: float
    option_type: OptionType | None = None
    strike_price: float | None = None
    expiry: str | None = None
    limit_price: float | None = None
    stop_loss_percent: float | None = None
    target_percent: float | None = None
    trailing_stop_percent: float | None = None
    # Step 12 additions
    trade_id: str | None = None
    exchange: str | None = None
    product_type: str | None = None
    trigger_price: float | None = None
    risk_metadata: dict = field(default_factory=dict)
    # Position Mark-to-Market Integration addition — the contract's Dhan
    # security_id, carried onto the resulting Position so PositionPriceRouter
    # can subscribe/match live ticks for it. `exchange` above (Step 12,
    # previously always unpopulated on the auto-routed path) now carries the
    # matching exchange segment — see TradingOrchestrator._route_risk_to_execution().
    security_id: str | None = None


@dataclass(slots=True)
class Order:
    """
    A single order and its execution outcome. Mutable — status/fill fields
    are set once the broker resolves the order (immediately, for MARKET).
    """

    order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    strategy_name: str
    status: OrderStatus
    created_at: datetime
    limit_price: float | None = None
    filled_price: float | None = None
    filled_quantity: int | None = None
    filled_at: datetime | None = None
    rejection_reason: str | None = None
