"""
domain/interfaces/broker.py

IBroker — the ONLY thing TradingEngine is allowed to depend on for
execution. PaperBroker implements this today; a future DhanBroker
implements the exact same contract to place real orders. TradingEngine's
code does not change one line when that swap happens — only the DI
wiring that decides which implementation to construct changes (see
api/dependencies/broker.py).

Every method here is deliberately provider-agnostic: no Dhan-specific
types, no paper-specific types. Just Order / Position / Trade / WalletSnapshot.

get_wallet/get_open_positions/get_orders/get_trades became async in
Step 12. They were sync in Step 10 because PaperBroker's implementation
is pure in-memory lookups — but DhanBroker's real equivalents require a
network call to Dhan, and a sync method can't await one without either
nesting event loops (which crashes) or maintaining a separately-refreshed
cache (which introduces staleness a trader relying on this for real
capital shouldn't have to reason about). Building the second real
implementation of this interface is exactly what exposed the gap; fixing
it here means the contract now genuinely works for both.
"""

from abc import ABC, abstractmethod

from src.domain.entities.order import Order, OrderRequest
from src.domain.entities.position import ExitReason, Position
from src.domain.entities.trade import Trade
from src.domain.entities.wallet import WalletSnapshot


class IBroker(ABC):
    """Abstract execution + account interface. PAPER and LIVE both implement this."""

    @abstractmethod
    async def start(self) -> None:
        """Activate the broker session — place_order() rejects everything until this is called."""
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        """
        Deactivate the broker session.

        Force-closes every open position at its last known price with
        ExitReason.MARKET_CLOSE (mirrors intraday auto-square-off), then
        stops accepting new orders until start() is called again.
        """
        raise NotImplementedError

    @abstractmethod
    async def place_order(self, request: OrderRequest) -> Order:
        """
        Submit an order. Always returns an Order — REJECTED is a valid,
        non-exceptional outcome (see rejection_reason), never an exception,
        for the ordinary "insufficient capital" / "duplicate position" /
        risk-limit cases. Only truly unexpected failures raise.
        """
        raise NotImplementedError

    @abstractmethod
    async def close_position(self, symbol: str, price: float, reason: ExitReason) -> Trade:
        """Close an open position at `price`, e.g. for a manual exit."""
        raise NotImplementedError

    @abstractmethod
    async def update_market_price(self, symbol: str, price: float) -> list[Trade]:
        """
        Mark an open position for `symbol` to market and check target /
        stop-loss / trailing-stop. Returns any trades this price update
        caused to auto-close (usually 0 or 1).
        """
        raise NotImplementedError

    @abstractmethod
    async def get_wallet(self) -> WalletSnapshot:
        raise NotImplementedError

    @abstractmethod
    async def get_open_positions(self) -> list[Position]:
        raise NotImplementedError

    @abstractmethod
    async def get_orders(self) -> list[Order]:
        raise NotImplementedError

    @abstractmethod
    async def get_trades(self) -> list[Trade]:
        raise NotImplementedError

    @abstractmethod
    async def reset(self) -> None:
        """Restore initial capital and clear all positions/orders/trades."""
        raise NotImplementedError
