"""
services/scanner_market_data_adapter.py

ScannerMarketDataAdapter — the glue InstrumentMetadata alone can't
provide: live bid/ask/volume/OI. Two hard constraints shape this class:

  1. Must not modify the WebSocket Engine (MarketDataService). This
     adapter only ever calls MarketDataService's existing PUBLIC methods
     (on_tick, subscribe, is_connected) — exactly the same relationship
     the dev-testing routes in api/v1/routes/market.py and the default
     `_log_tick` callback in api/app.py already have with it. Adding one
     more on_tick subscriber is not a modification.

  2. Must not modify the Instrument Selection Engine. Step 10.5's
     SubscriptionManager already accepts a MarketDataService and would
     be the "natural" place to request Full-mode ticks — but it's
     wired with market_data_service=None (that engine's own DI file
     documents this as deliberately deferred), and even if it were
     wired, it subscribes in "ticker" mode, which carries LTP only, not
     the bid/ask/OI depth the scanner's Spread/Liquidity filters need.
     Rather than touch that file, this adapter independently subscribes
     the SAME watchlist instruments in "full" mode. MarketDataService
     already dedups by (mode, instrument) internally, so double-
     subscribing the same contract under "ticker" (if ever wired
     upstream) and "full" (here) is harmless — both packet types simply
     flow to whichever callbacks are registered.

Binding is lazy and idempotent (bind() may be called on every request)
because MarketDataService itself is only constructed inside app.py's
lifespan, on app.state — unreachable at this module's import time, same
constraint DhanInstrumentProvider and DhanBroker were built under.

Honest scope note: until (a) POST /market/connect has been called and
(b) ensure_subscribed() has actually sent a subscription for a given
contract, get_snapshot() returns None for it and ScannerEngine falls
back to the Instrument Selection Engine's own last_price (see
scanner_engine.py::_build_candidate) — real market data, just refreshed
on that engine's cadence rather than tick-by-tick, with volume/bid/ask
honestly left absent rather than fabricated.
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.instrument_metadata import InstrumentMetadata
from src.infrastructure.dhan.market_feed.models import FullData, Instrument, OIData, QuoteData, TickData, TickerData
from src.services.market_data_service import MarketDataService


@dataclass(slots=True)
class TickSnapshot:
    ltp: float | None
    volume: int | None
    bid: float | None
    ask: float | None
    bid_qty: int | None
    ask_qty: int | None
    oi: int | None
    timestamp: datetime


class ScannerMarketDataAdapter:
    def __init__(self) -> None:
        self._market_data_service: MarketDataService | None = None
        self._registered = False
        self._snapshots: dict[str, TickSnapshot] = {}

    @property
    def is_bound(self) -> bool:
        return self._market_data_service is not None

    def bind(self, market_data_service: MarketDataService) -> None:
        """Idempotent — safe to call on every request; only registers the tick callback once."""
        self._market_data_service = market_data_service
        if not self._registered:
            market_data_service.on_tick(self._handle_tick)
            self._registered = True
            logger.info("ScannerMarketDataAdapter: registered on_tick callback")

    async def ensure_subscribed(self, instruments: list[InstrumentMetadata]) -> None:
        """Subscribes any not-yet-subscribed watchlist instruments in 'full' mode (bid/ask/OI depth)."""
        if self._market_data_service is None or not self._market_data_service.is_connected:
            logger.warning(
                f"ScannerMarketDataAdapter: market data feed not connected — "
                f"{len(instruments)} instrument(s) left without live subscriptions"
            )
            return
        targets = [Instrument(exchange_segment=i.exchange, security_id=i.security_id) for i in instruments]
        if targets:
            await self._market_data_service.subscribe(targets, mode="full")

    def get_snapshot(self, security_id: str) -> TickSnapshot | None:
        return self._snapshots.get(security_id)

    def _handle_tick(self, tick: TickData) -> None:
        security_id = str(tick.security_id)
        now = datetime.now(timezone.utc)

        if isinstance(tick, TickerData):
            self._snapshots[security_id] = TickSnapshot(
                ltp=tick.ltp, volume=None, bid=None, ask=None, bid_qty=None, ask_qty=None, oi=None, timestamp=now
            )
        elif isinstance(tick, QuoteData):
            self._snapshots[security_id] = TickSnapshot(
                ltp=tick.ltp, volume=tick.volume, bid=None, ask=None, bid_qty=None, ask_qty=None, oi=None,
                timestamp=now,
            )
        elif isinstance(tick, FullData):
            best_bid = tick.bids[0] if tick.bids else None
            best_ask = tick.asks[0] if tick.asks else None
            self._snapshots[security_id] = TickSnapshot(
                ltp=tick.ltp, volume=tick.volume,
                bid=best_bid.price if best_bid else None, ask=best_ask.price if best_ask else None,
                bid_qty=best_bid.quantity if best_bid else None, ask_qty=best_ask.quantity if best_ask else None,
                oi=tick.oi, timestamp=now,
            )
        elif isinstance(tick, OIData):
            existing = self._snapshots.get(security_id)
            if existing is not None:
                existing.oi = tick.oi
                existing.timestamp = now
        # PrevCloseData carries no fields this scanner uses — ignored.
