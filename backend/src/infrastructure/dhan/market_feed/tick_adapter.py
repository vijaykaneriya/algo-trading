"""
infrastructure/dhan/market_feed/tick_adapter.py

Converts a decoded Dhan feed packet (TickData) into the domain-level Tick
that CandleBuilder consumes. This is the Clean Architecture boundary:
CandleBuilder and every other domain/service-layer module stay completely
free of Dhan's packet formats, response codes, and binary layouts.

Typical wiring (not done in this step — see services/candle_builder.py):
    market_data_service.on_tick(lambda data: candle_builder.process_tick(to_domain_tick(data)))
"""

from datetime import datetime, timezone

from src.domain.entities.tick import Tick
from src.infrastructure.dhan.market_feed.models import (
    FullData,
    QuoteData,
    TickData,
    TickerData,
)

# Confirmed by comparing live LTT values against wall-clock UTC across
# multiple samples: Dhan's feed sends LTT as India Standard Time encoded
# into the epoch as if it were already UTC, so a naive UTC conversion is
# consistently ~5:30 ahead of true UTC. Subtracting this offset corrects
# it — without it, every downstream candle/signal timestamp is ~5.5
# hours in the future, which makes DecisionEngine reject every signal
# with "signal_timestamp is in the future".
_IST_OFFSET_SECONDS = 5 * 3600 + 30 * 60  # IST is UTC+5:30


def to_domain_tick(data: TickData) -> Tick | None:
    """
    Convert a decoded Dhan packet into a domain Tick.

    Returns None for packets that carry no trade to build a candle from
    (OIData, PrevCloseData) — CandleBuilder should simply skip those.

    Volume is only available from Quote/Full packets, via LTQ (the
    quantity of that specific last trade — the correct value to sum into
    a candle's volume). Ticker packets carry no quantity at all, so their
    ticks get volume=0; subscribe in 'quote' or 'full' mode
    (see api/v1/routes/market.py) if candle volume matters.
    """
    if isinstance(data, TickerData):
        return Tick(
            symbol=str(data.security_id),
            exchange=data.exchange_segment_str,
            price=data.ltp,
            volume=0.0,
            timestamp=datetime.fromtimestamp(data.ltt - _IST_OFFSET_SECONDS, tz=timezone.utc),
        )
    if isinstance(data, (QuoteData, FullData)):
        return Tick(
            symbol=str(data.security_id),
            exchange=data.exchange_segment_str,
            price=data.ltp,
            volume=float(data.ltq),
            timestamp=datetime.fromtimestamp(data.ltt - _IST_OFFSET_SECONDS, tz=timezone.utc),
        )
    return None
