"""
tests/unit/test_position_price_router.py

Unit-level regression coverage for PositionPriceRouter in isolation
(mocked IBroker/MarketDataService) — proves the tick-routing and
open-position-tracking contract on its own, independent of the full
Decision->Risk->Execution chain (see
tests/unit/test_e2e_position_mark_to_market_regression.py for that).
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.infrastructure.dhan.market_feed.models import OIData, TickerData
from src.services.position_price_router import PositionPriceRouter


def _opened_event(symbol="NIFTY_50-2026-08-04-24350-CE", security_id="99001", exchange_segment="NSE_FNO", trade_id="MT-1"):
    return TradeEvent(
        TradeEventType.TRADE_OPENED,
        {"trade_id": trade_id, "symbol": symbol, "status": "OPEN", "security_id": security_id, "exchange_segment": exchange_segment},
    )


def _closed_event(symbol="NIFTY_50-2026-08-04-24350-CE", trade_id="MT-1"):
    return TradeEvent(TradeEventType.TRADE_CLOSED, {"trade_id": trade_id, "symbol": symbol, "status": "TARGET_HIT"})


def _tick(security_id: int = 99001, ltp: float = 150.0) -> TickerData:
    return TickerData(exchange_segment=2, security_id=security_id, ltp=ltp, ltt=1_753_000_000)


async def _settle() -> None:
    """Let any asyncio.create_task() scheduled by a sync event handler actually run."""
    await asyncio.sleep(0)


class TestHandleTick:
    async def test_tick_for_a_tracked_symbol_updates_market_price(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)
        router.on_trade_event(_opened_event())

        await router.handle_tick(_tick(security_id=99001, ltp=152.5))

        broker.update_market_price.assert_awaited_once_with("NIFTY_50-2026-08-04-24350-CE", 152.5)

    async def test_tick_for_an_unknown_symbol_is_a_no_op(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)

        await router.handle_tick(_tick(security_id=12345, ltp=100.0))

        broker.update_market_price.assert_not_awaited()

    async def test_tick_for_a_closed_position_is_ignored(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)
        router.on_trade_event(_opened_event())
        router.on_trade_event(_closed_event())

        await router.handle_tick(_tick(security_id=99001, ltp=200.0))

        broker.update_market_price.assert_not_awaited()

    async def test_non_trade_packet_does_not_raise(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)
        router.on_trade_event(_opened_event())

        await router.handle_tick(OIData(exchange_segment=2, security_id=99001, oi=1000))

        broker.update_market_price.assert_not_awaited()


class TestOpenPositionTracking:
    async def test_trade_opened_without_security_id_is_not_tracked(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)
        event = TradeEvent(TradeEventType.TRADE_OPENED, {"trade_id": "MT-2", "symbol": "NIFTY_50-X", "status": "OPEN"})

        router.on_trade_event(event)
        await router.handle_tick(_tick(security_id=99001, ltp=150.0))

        broker.update_market_price.assert_not_awaited()

    async def test_trade_recovered_is_tracked_the_same_as_trade_opened(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker)
        event = TradeEvent(
            TradeEventType.TRADE_RECOVERED,
            {"trade_id": "MT-3", "symbol": "SYM", "status": "OPEN", "security_id": "555", "exchange_segment": "NSE_FNO"},
        )

        router.on_trade_event(event)
        await router.handle_tick(_tick(security_id=555, ltp=42.0))

        broker.update_market_price.assert_awaited_once_with("SYM", 42.0)


class TestLiveSubscription:
    async def test_trade_opened_subscribes_the_contract(self):
        broker = AsyncMock()
        market_data = MagicMock()
        market_data.is_connected = True
        market_data.subscribe = AsyncMock()
        router = PositionPriceRouter(broker, market_data)

        router.on_trade_event(_opened_event())
        await _settle()

        market_data.subscribe.assert_awaited_once()
        instruments, kwargs = market_data.subscribe.call_args.args, market_data.subscribe.call_args.kwargs
        assert instruments[0][0].security_id == "99001"
        assert instruments[0][0].exchange_segment == "NSE_FNO"
        assert kwargs["mode"] == "ticker"

    async def test_reopening_the_same_contract_does_not_resubscribe(self):
        broker = AsyncMock()
        market_data = MagicMock()
        market_data.is_connected = True
        market_data.subscribe = AsyncMock()
        router = PositionPriceRouter(broker, market_data)

        router.on_trade_event(_opened_event())
        await _settle()
        router.on_trade_event(_closed_event())
        router.on_trade_event(_opened_event())
        await _settle()

        market_data.subscribe.assert_awaited_once()

    async def test_no_market_data_service_configured_does_not_raise(self):
        broker = AsyncMock()
        router = PositionPriceRouter(broker, market_data_service=None)

        router.on_trade_event(_opened_event())
        await _settle()

        await router.handle_tick(_tick(security_id=99001, ltp=10.0))
        broker.update_market_price.assert_awaited_once()

    async def test_disconnected_feed_logs_and_does_not_raise(self):
        broker = AsyncMock()
        market_data = MagicMock()
        market_data.is_connected = False
        market_data.subscribe = AsyncMock()
        router = PositionPriceRouter(broker, market_data)

        router.on_trade_event(_opened_event())
        await _settle()

        market_data.subscribe.assert_not_awaited()
