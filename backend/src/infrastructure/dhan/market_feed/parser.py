"""
infrastructure/dhan/market_feed/parser.py

Binary packet parser for Dhan Live Market Feed responses.

All data is in Little Endian format (confirmed from Dhan docs).
struct format prefix '<' = Little Endian.

Packet byte layouts confirmed from:
  https://dhanhq.co/docs/v2/live-market-feed/
"""

import struct
from loguru import logger

from src.infrastructure.dhan.market_feed.models import (
    ExchangeSegmentCode,
    FullData,
    MarketDepthEntry,
    OIData,
    PrevCloseData,
    QuoteData,
    ResponseCode,
    TickData,
    TickerData,
)


def parse_response_header(data: bytes) -> tuple[int, int, int, int]:
    """
    Parse the 8-byte response header common to all Dhan feed packets.

    Header layout (Little Endian, confirmed from docs):
      Byte 0      : response_code  (uint8)
      Bytes 1–2   : message_length (uint16)
      Byte 3      : exchange_segment (uint8)
      Bytes 4–7   : security_id   (uint32)

    Returns: (response_code, message_length, exchange_segment, security_id)
    """
    if len(data) < 8:
        raise ValueError(f"Packet too short for header: {len(data)} bytes")

    response_code = data[0]                                  # byte 0: uint8
    message_length = struct.unpack_from("<H", data, 1)[0]   # bytes 1-2: uint16 LE
    exchange_segment = data[3]                               # byte 3: uint8
    security_id = struct.unpack_from("<I", data, 4)[0]      # bytes 4-7: uint32 LE

    return response_code, message_length, exchange_segment, security_id


def parse_ticker_packet(data: bytes) -> TickerData:
    """
    Parse a Ticker packet (Response Code 2).

    Layout after header (bytes 8 onward, Little Endian):
      Bytes 8-11  : LTP   float32
      Bytes 12-15 : LTT   uint32

    ⚠️  Note: The docs describe this as "Bytes 9-12 (4 bytes)" using 1-indexed
    notation for the payload. In 0-indexed terms (struct offsets), LTP starts
    at byte 8 (immediately after the 8-byte header).

    Source: https://dhanhq.co/docs/v2/live-market-feed/#ticker-packet
    """
    _, _, exchange_segment, security_id = parse_response_header(data)
    ltp = struct.unpack_from("<f", data, 8)[0]    # float32 LE
    ltt = struct.unpack_from("<I", data, 12)[0]   # uint32 LE
    return TickerData(
        exchange_segment=exchange_segment,
        security_id=security_id,
        ltp=round(ltp, 2),
        ltt=ltt,
    )


def parse_prev_close_packet(data: bytes) -> PrevCloseData:
    """
    Parse a Prev Close packet (Response Code 6).

    Layout after header:
      Bytes 8-11  : prev_close float32
      Bytes 12-15 : prev_oi    uint32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#prev-close
    """
    _, _, exchange_segment, security_id = parse_response_header(data)
    prev_close = struct.unpack_from("<f", data, 8)[0]
    prev_oi = struct.unpack_from("<I", data, 12)[0]
    return PrevCloseData(
        exchange_segment=exchange_segment,
        security_id=security_id,
        prev_close=round(prev_close, 2),
        prev_oi=prev_oi,
    )


def parse_quote_packet(data: bytes) -> QuoteData:
    """
    Parse a Quote packet (Response Code 4).

    Layout after header (bytes 8 onward):
      8-11  : LTP            float32
      12-13 : LTQ            uint16
      14-17 : LTT            uint32
      18-21 : avg_trade_price float32
      22-25 : volume         uint32
      26-29 : total_buy_qty  uint32
      30-33 : total_sell_qty uint32
      34-37 : open           float32
      38-41 : close          float32
      42-45 : high           float32
      46-49 : low            float32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#quote-packet
    """
    _, _, exchange_segment, security_id = parse_response_header(data)
    ltp = struct.unpack_from("<f", data, 8)[0]
    ltq = struct.unpack_from("<H", data, 12)[0]
    ltt = struct.unpack_from("<I", data, 14)[0]
    avg = struct.unpack_from("<f", data, 18)[0]
    vol = struct.unpack_from("<I", data, 22)[0]
    tbq = struct.unpack_from("<I", data, 26)[0]
    tsq = struct.unpack_from("<I", data, 30)[0]
    opn = struct.unpack_from("<f", data, 34)[0]
    cls = struct.unpack_from("<f", data, 38)[0]
    hgh = struct.unpack_from("<f", data, 42)[0]
    low = struct.unpack_from("<f", data, 46)[0]
    return QuoteData(
        exchange_segment=exchange_segment,
        security_id=security_id,
        ltp=round(ltp, 2),
        ltq=ltq,
        ltt=ltt,
        avg_trade_price=round(avg, 2),
        volume=vol,
        total_buy_qty=tbq,
        total_sell_qty=tsq,
        open=round(opn, 2),
        close=round(cls, 2),
        high=round(hgh, 2),
        low=round(low, 2),
    )


def parse_oi_packet(data: bytes) -> OIData:
    """
    Parse an OI Data packet (Response Code 5).

    Layout after header:
      Bytes 8-11 : oi uint32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#oi-data
    """
    _, _, exchange_segment, security_id = parse_response_header(data)
    oi = struct.unpack_from("<I", data, 8)[0]
    return OIData(
        exchange_segment=exchange_segment,
        security_id=security_id,
        oi=oi,
    )


def _parse_market_depth_levels(data: bytes, offset: int, count: int) -> list[MarketDepthEntry]:
    """
    Parse `count` market depth levels starting at `offset`.

    Each level in the Full Packet is 20 bytes (confirmed from docs):
      Bytes 1-4  : price   float32
      Bytes 5-8  : qty     uint32
      Bytes 9-10 : orders  uint16
      Bytes 11-12: padding uint16

    Source: https://dhanhq.co/docs/v2/live-market-feed/#full-packet
    """
    levels = []
    for i in range(count):
        pos = offset + i * 20
        price = struct.unpack_from("<f", data, pos)[0]
        qty = struct.unpack_from("<I", data, pos + 4)[0]
        orders = struct.unpack_from("<H", data, pos + 8)[0]
        levels.append(MarketDepthEntry(
            price=round(price, 2),
            quantity=qty,
            orders=orders,
        ))
    return levels


def parse_full_packet(data: bytes) -> FullData:
    """
    Parse a Full packet (Response Code 8).

    Layout after header (bytes 8 onward):
      8-11  : LTP float32
      12-13 : LTQ uint16
      14-17 : LTT uint32
      18-21 : avg_trade_price float32
      22-25 : volume uint32
      26-29 : total_buy_qty uint32
      30-33 : total_sell_qty uint32
      34-37 : open float32
      38-41 : close float32
      42-45 : high float32
      46-49 : low float32
      50-53 : oi uint32
      54-57 : oi_day_high uint32
      58-61 : oi_day_low uint32
      62-161: market depth (5 bids + 5 asks, each 20 bytes = 100 bytes total)

    Source: https://dhanhq.co/docs/v2/live-market-feed/#full-packet
    """
    _, _, exchange_segment, security_id = parse_response_header(data)
    ltp = struct.unpack_from("<f", data, 8)[0]
    ltq = struct.unpack_from("<H", data, 12)[0]
    ltt = struct.unpack_from("<I", data, 14)[0]
    avg = struct.unpack_from("<f", data, 18)[0]
    vol = struct.unpack_from("<I", data, 22)[0]
    tbq = struct.unpack_from("<I", data, 26)[0]
    tsq = struct.unpack_from("<I", data, 30)[0]
    opn = struct.unpack_from("<f", data, 34)[0]
    cls = struct.unpack_from("<f", data, 38)[0]
    hgh = struct.unpack_from("<f", data, 42)[0]
    low = struct.unpack_from("<f", data, 46)[0]
    oi = struct.unpack_from("<I", data, 50)[0]
    oi_dh = struct.unpack_from("<I", data, 54)[0]
    oi_dl = struct.unpack_from("<I", data, 58)[0]

    bids = _parse_market_depth_levels(data, offset=62, count=5)
    asks = _parse_market_depth_levels(data, offset=62 + 100, count=5)

    return FullData(
        exchange_segment=exchange_segment,
        security_id=security_id,
        ltp=round(ltp, 2),
        ltq=ltq,
        ltt=ltt,
        avg_trade_price=round(avg, 2),
        volume=vol,
        total_buy_qty=tbq,
        total_sell_qty=tsq,
        open=round(opn, 2),
        close=round(cls, 2),
        high=round(hgh, 2),
        low=round(low, 2),
        oi=oi,
        oi_day_high=oi_dh,
        oi_day_low=oi_dl,
        bids=bids,
        asks=asks,
    )


def parse_packet(data: bytes) -> TickData | None:
    """
    Entry point — dispatch binary packet to the correct parser based on response code.

    Returns None for unrecognised or disconnect packets (handled separately).
    """
    if len(data) < 1:
        return None

    response_code = data[0]

    try:
        if response_code == ResponseCode.TICKER:
            return parse_ticker_packet(data)
        elif response_code == ResponseCode.PREV_CLOSE:
            return parse_prev_close_packet(data)
        elif response_code == ResponseCode.QUOTE:
            return parse_quote_packet(data)
        elif response_code == ResponseCode.OI:
            return parse_oi_packet(data)
        elif response_code == ResponseCode.FULL:
            return parse_full_packet(data)
        elif response_code == ResponseCode.DISCONNECT:
            # Disconnect packet — handled in the connection loop, not here
            return None
        else:
            logger.debug(f"Unknown response code: {response_code}")
            return None
    except struct.error as e:
        logger.warning(f"Failed to parse packet (code={response_code}, len={len(data)}): {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected parse error (code={response_code}): {e}")
        return None
