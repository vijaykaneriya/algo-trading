"""
services/position_price_router.py

PositionPriceRouter — the missing link that lets Target / Stop-Loss /
Trailing-Stop ever fire live: routes real ticks into
IBroker.update_market_price(), which nothing in the codebase called
before this (TradingEngine.on_price_update() was its only intended
caller, and TradingEngine itself is orphaned — zero live callers).
TradeManagementEngine's own module docstring already anticipated this
exact class: "Price marking instead comes from get_open_positions()'s
current_price, kept fresh by whatever already calls
update_market_price() elsewhere (e.g. a live tick feed) for its own
simpler purposes." This is that live tick feed.

Wired the same way LiveSignalRouter is: TradingOrchestrator.start()
registers handle_tick() with MarketDataService.on_tick() only when
configured to (OrchestratorConfig.auto_wire_market_data) — this class
has zero effect on its own.

Why open positions are tracked here keyed by security_id, not `symbol`
(the task's own suggested `dict[str, Position]`/`dict[str, symbol]`
shape assumed symbol-keyed ticks):
  Ticks arrive keyed by Dhan's numeric security_id (see
  infrastructure/dhan/market_feed/tick_adapter.py::to_domain_tick —
  `symbol=str(data.security_id)`), never by the human trading_symbol
  Position.symbol/IBroker use. A dict keyed by symbol would never match
  a single real tick. security_id only became available to track at all
  because DecisionResult/TradeRequest/OrderRequest/Position now carry it
  end-to-end (see each entity's own docstring) — before that addition,
  this router would have had nothing to key on.

Why this also subscribes contracts, not just routes ticks:
  Investigated before writing this class: nothing in the codebase ever
  subscribes a specific OPTION CONTRACT on the WebSocket feed today.
  InstrumentResolutionService (the live multi-index/Strategy-Builder
  path that produces real trades) resolves prices via a one-off REST
  call per its own docstring ("not a second live subscription engine")
  — no subscribe() call anywhere in that file. The only on_tick
  subscription touching option-level instruments is
  ScannerMarketDataAdapter's scanner watchlist, which has no
  relationship to what a strategy actually traded. Without this
  router also subscribing, it would receive zero real ticks for the
  positions it exists to mark to market — reproducing Bug 3's exact
  "wired but dead" failure in a new location. So on TRADE_OPENED/
  TRADE_RECOVERED, if the position carries a security_id this process
  hasn't already subscribed, this router subscribes it itself in
  'ticker' mode (LTP only — sufficient for mark-to-market) via the SAME
  shared MarketDataService — no second WebSocket connection, and
  MarketDataService.subscribe() itself already dedups by (mode,
  instrument), so this can never double-subscribe.

Only stores security_id -> symbol (a string), not a Position object:
  handle_tick()'s only need is the symbol to pass to
  IBroker.update_market_price(symbol, price) — the broker itself
  remains the single source of truth for current_price/target/stop.
  Storing a second, independently-mutated copy of Position here would
  just be a staleness risk with no benefit.
"""

import asyncio

from loguru import logger

from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.domain.interfaces.broker import IBroker
from src.infrastructure.dhan.market_feed.models import Instrument
from src.infrastructure.dhan.market_feed.tick_adapter import to_domain_tick
from src.services.market_data_service import MarketDataService


class PositionPriceRouter:
    def __init__(self, broker: IBroker, market_data_service: MarketDataService | None = None) -> None:
        self._broker = broker
        self._market_data_service = market_data_service
        self._symbol_by_security_id: dict[str, str] = {}
        self._security_id_by_symbol: dict[str, str] = {}
        self._subscribed_security_ids: set[str] = set()

    # ── Tick ingestion (hot path — register with MarketDataService.on_tick()) ──

    async def handle_tick(self, raw_tick) -> None:
        """
        Register directly with MarketDataService.on_tick(), same as
        LiveSignalRouter.handle_tick() — see TradingOrchestrator.start().

        O(1): a dict lookup and an early return for every tick that isn't
        for a symbol this router is tracking an open position for (the
        overwhelming majority). No broker query, no logging, no
        allocation, no scan of any collection happens on that path.
        """
        tick = to_domain_tick(raw_tick)
        if tick is None:
            return
        symbol = self._symbol_by_security_id.get(tick.symbol)
        if symbol is None:
            return
        await self._broker.update_market_price(symbol, tick.price)

    # ── Open-position tracking (reactive — TradeManagementEngine events only) ──

    def on_trade_event(self, event: TradeEvent) -> None:
        """Register with TradeManagementEngine.on_event() — see api/dependencies/position_price_router.py."""
        if event.event_type in (TradeEventType.TRADE_OPENED, TradeEventType.TRADE_RECOVERED):
            self._track_opened(event)
        elif event.event_type is TradeEventType.TRADE_CLOSED:
            self._track_closed(event)

    def _track_opened(self, event: TradeEvent) -> None:
        symbol = event.payload.get("symbol")
        security_id = event.payload.get("security_id")
        exchange_segment = event.payload.get("exchange_segment")

        if not security_id:
            logger.warning(
                f"PositionPriceRouter: '{symbol}' opened with no security_id on record — "
                f"cannot mark it to market from live ticks (see Position.security_id's own docstring)"
            )
            return

        self._symbol_by_security_id[security_id] = symbol
        self._security_id_by_symbol[symbol] = security_id
        logger.info(f"PositionPriceRouter: now tracking '{symbol}' | security_id={security_id}")

        if exchange_segment and security_id not in self._subscribed_security_ids:
            self._subscribed_security_ids.add(security_id)
            asyncio.create_task(self._subscribe(symbol, security_id, exchange_segment))

    def _track_closed(self, event: TradeEvent) -> None:
        symbol = event.payload.get("symbol")
        security_id = self._security_id_by_symbol.pop(symbol, None)
        if security_id is not None:
            self._symbol_by_security_id.pop(security_id, None)
            logger.info(f"PositionPriceRouter: stopped tracking '{symbol}' | security_id={security_id}")
        # Deliberately does not unsubscribe: the same contract can reopen a
        # position later this session, MarketDataService.subscribe() already
        # dedups, and unsubscribing is a WebSocket-management optimization
        # outside this task's scope, not a correctness requirement.

    async def _subscribe(self, symbol: str, security_id: str, exchange_segment: str) -> None:
        if self._market_data_service is None:
            return
        try:
            if not self._market_data_service.is_connected:
                logger.warning(
                    f"PositionPriceRouter: cannot subscribe '{symbol}' (security_id={security_id}) — "
                    f"market data feed not connected"
                )
                return
            await self._market_data_service.subscribe(
                [Instrument(exchange_segment=exchange_segment, security_id=security_id)], mode="ticker"
            )
            logger.info(f"PositionPriceRouter: subscribed live ticks for '{symbol}' | security_id={security_id} segment={exchange_segment}")
        except Exception as exc:
            logger.error(f"PositionPriceRouter: failed to subscribe '{symbol}' (security_id={security_id}): {exc}")
