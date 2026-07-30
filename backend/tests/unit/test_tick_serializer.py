"""
tests/unit/test_tick_serializer.py

serialize_tick() must produce the exact wire shape the frontend's
`RawMarketTick` expects (core/realtime/models/market-tick.model.ts) —
`security_id` always present (as a string), everything else present
only when the specific packet variant actually carries it. Never
raises regardless of which TickData variant arrives.
"""

from src.api.realtime.tick_serializer import serialize_tick
from src.infrastructure.dhan.market_feed.models import (
    FullData,
    MarketDepthEntry,
    OIData,
    PrevCloseData,
    QuoteData,
    TickerData,
)


def test_ticker_data_produces_last_price_only():
    tick = TickerData(exchange_segment=1, security_id=12345, ltp=150.5, ltt=1_700_000_000)
    payload = serialize_tick(tick)
    assert payload == {"security_id": "12345", "last_price": 150.5}


def test_quote_data_produces_last_price_and_volume():
    tick = QuoteData(
        exchange_segment=1,
        security_id=12345,
        ltp=150.5,
        ltq=10,
        ltt=1_700_000_000,
        avg_trade_price=150.0,
        volume=5000,
        total_buy_qty=100,
        total_sell_qty=90,
        open=148.0,
        close=149.0,
        high=152.0,
        low=147.0,
    )
    payload = serialize_tick(tick)
    assert payload == {"security_id": "12345", "last_price": 150.5, "volume": 5000}


def test_oi_data_produces_oi_only():
    tick = OIData(exchange_segment=1, security_id=12345, oi=42000)
    payload = serialize_tick(tick)
    assert payload == {"security_id": "12345", "oi": 42000}


def test_prev_close_data_produces_security_id_only():
    tick = PrevCloseData(exchange_segment=1, security_id=12345, prev_close=149.0, prev_oi=100)
    payload = serialize_tick(tick)
    assert payload == {"security_id": "12345"}


def test_full_data_produces_every_field_including_best_bid_ask():
    tick = FullData(
        exchange_segment=1,
        security_id=12345,
        ltp=150.5,
        ltq=10,
        ltt=1_700_000_000,
        avg_trade_price=150.0,
        volume=5000,
        total_buy_qty=100,
        total_sell_qty=90,
        open=148.0,
        close=149.0,
        high=152.0,
        low=147.0,
        oi=42000,
        oi_day_high=43000,
        oi_day_low=41000,
        bids=[MarketDepthEntry(price=150.0, quantity=10, orders=2), MarketDepthEntry(price=149.9, quantity=20, orders=1)],
        asks=[MarketDepthEntry(price=150.1, quantity=15, orders=3)],
    )
    payload = serialize_tick(tick)
    assert payload == {
        "security_id": "12345",
        "last_price": 150.5,
        "volume": 5000,
        "oi": 42000,
        "bid": 150.0,
        "ask": 150.1,
    }


def test_full_data_with_no_depth_omits_bid_ask():
    tick = FullData(
        exchange_segment=1,
        security_id=12345,
        ltp=150.5,
        ltq=10,
        ltt=1_700_000_000,
        avg_trade_price=150.0,
        volume=5000,
        total_buy_qty=100,
        total_sell_qty=90,
        open=148.0,
        close=149.0,
        high=152.0,
        low=147.0,
        oi=42000,
        oi_day_high=43000,
        oi_day_low=41000,
        bids=[],
        asks=[],
    )
    payload = serialize_tick(tick)
    assert "bid" not in payload
    assert "ask" not in payload
