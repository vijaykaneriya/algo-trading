"""
api/realtime/tick_serializer.py

Converts one decoded Dhan feed packet (`TickData` — a union of
TickerData/QuoteData/FullData/OIData/PrevCloseData, see
infrastructure/dhan/market_feed/models.py) into the wire shape the
frontend's `RawMarketTick` (core/realtime/models/market-tick.model.ts)
expects: `{security_id, last_price?, volume?, oi?, bid?, ask?}`, all
optional except `security_id`. Every `TickData` variant carries
`security_id`; the rest of the fields are read with `getattr(..., None)`
since which ones exist depends entirely on which packet type arrived —
a `TickerData` (LTP only) produces a payload with only `last_price` set,
an `OIData` packet produces one with only `oi` set, and so on. Never
raises on a variant missing a field; `last_price`/`volume`/etc. simply
stay absent, matching `toMarketTick()`'s own null-defaulting on the
frontend.
"""

from typing import Any


def serialize_tick(tick: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"security_id": str(tick.security_id)}

    ltp = getattr(tick, "ltp", None)
    if ltp is not None:
        payload["last_price"] = ltp

    volume = getattr(tick, "volume", None)
    if volume is not None:
        payload["volume"] = volume

    oi = getattr(tick, "oi", None)
    if oi is not None:
        payload["oi"] = oi

    # Best bid/ask — only FullData carries depth (5 levels); level 0 is the best.
    bids = getattr(tick, "bids", None)
    if bids:
        payload["bid"] = bids[0].price

    asks = getattr(tick, "asks", None)
    if asks:
        payload["ask"] = asks[0].price

    return payload
