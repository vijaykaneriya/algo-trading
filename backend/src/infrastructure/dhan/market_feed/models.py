"""
infrastructure/dhan/market_feed/models.py

Data models for Dhan Live Market Feed binary packets.

All byte positions and sizes confirmed from official docs:
  https://dhanhq.co/docs/v2/live-market-feed/

All data is Little Endian (confirmed from docs):
  "The data on DhanHQ Websockets are sent in Little Endian."

Packet types (Feed Response Codes — confirmed from Annexure):
  2  = Ticker Data    (LTP + LTT)
  4  = Quote Data     (full trade data)
  5  = OI Data        (open interest, appended to Quote)
  6  = Prev Close     (sent on every new subscription)
  8  = Full Data      (Quote + Market Depth)
  50 = Feed Disconnect (server-side disconnect reason)
"""

from dataclasses import dataclass, field


# ── Feed Request Codes (confirmed from Annexure) ──────────────────
# https://dhanhq.co/docs/v2/annexure/#feed-request-code
class RequestCode:
    DISCONNECT = 12       # Graceful disconnect
    TICKER_SUBSCRIBE = 15
    TICKER_UNSUBSCRIBE = 21
    QUOTE_SUBSCRIBE = 16
    QUOTE_UNSUBSCRIBE = 22
    FULL_SUBSCRIBE = 17
    FULL_UNSUBSCRIBE = 23


# ── Feed Response Codes (confirmed from Annexure) ─────────────────
# https://dhanhq.co/docs/v2/annexure/#feed-response-code
class ResponseCode:
    TICKER = 2
    QUOTE = 4
    OI = 5
    PREV_CLOSE = 6
    FULL = 8
    DISCONNECT = 50


# ── Exchange Segment codes (confirmed from Annexure) ──────────────
# https://dhanhq.co/docs/v2/annexure/#exchange-segment
class ExchangeSegmentCode:
    NSE_EQ = 1
    NSE_FNO = 2
    NSE_CURRENCY = 3
    BSE_EQ = 4
    BSE_FNO = 5
    MCX_COMM = 7

    # String mapping for subscriptions (JSON format)
    STRING_TO_CODE = {
        "NSE_EQ": 1,
        "NSE_FNO": 2,
        "NSE_CURRENCY": 3,
        "BSE_EQ": 4,
        "BSE_FNO": 5,
        "MCX_COMM": 7,
    }
    CODE_TO_STRING = {v: k for k, v in STRING_TO_CODE.items()}


# ── Instrument subscription descriptor ───────────────────────────


@dataclass(frozen=True)
class Instrument:
    """
    Identifies one instrument for subscription/unsubscription.

    ExchangeSegment and SecurityId must match exactly what Dhan expects
    in the subscription JSON message.

    Source: https://dhanhq.co/docs/v2/live-market-feed/#adding-instruments
    """

    exchange_segment: str  # e.g. "NSE_EQ", "NSE_FNO"
    security_id: str       # e.g. "13", "1333"

    def to_dict(self) -> dict:
        return {
            "ExchangeSegment": self.exchange_segment,
            "SecurityId": self.security_id,
        }


# ── Decoded tick data models ──────────────────────────────────────


@dataclass
class TickerData:
    """
    Decoded Ticker Packet (Response Code 2).

    Binary layout (17 bytes total, Little Endian):
      Bytes 0–7   : Response Header (8 bytes)
        Byte  0   : response_code (uint8) = 2
        Bytes 1–2 : message_length (uint16)
        Byte  3   : padding (uint8)
        Byte  4   : exchange_segment (uint8)
        Bytes 5–8 : security_id (uint32)
      Bytes 9–12  : LTP as float32
      Bytes 13–16 : LTT as uint32 (epoch seconds)

    Source: https://dhanhq.co/docs/v2/live-market-feed/#ticker-packet
    """

    exchange_segment: int
    security_id: int
    ltp: float            # Last Traded Price
    ltt: int              # Last Traded Time (epoch seconds)
    exchange_segment_str: str = ""

    def __post_init__(self) -> None:
        self.exchange_segment_str = ExchangeSegmentCode.CODE_TO_STRING.get(
            self.exchange_segment, str(self.exchange_segment)
        )


@dataclass
class PrevCloseData:
    """
    Decoded Prev Close Packet (Response Code 6).

    Sent by Dhan immediately after subscribing to any instrument.
    Provides previous day close price for day-on-day comparison.

    Binary layout (17 bytes, Little Endian):
      Bytes 0–7   : Response Header
        Byte  0   : response_code (uint8) = 6
        Bytes 1–2 : message_length (uint16)
        Byte  3   : padding
        Byte  4   : exchange_segment (uint8)
        Bytes 5–8 : security_id (uint32)
      Bytes 9–12  : prev_close as float32
      Bytes 13–16 : prev_oi as uint32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#prev-close
    """

    exchange_segment: int
    security_id: int
    prev_close: float
    prev_oi: int
    exchange_segment_str: str = ""

    def __post_init__(self) -> None:
        self.exchange_segment_str = ExchangeSegmentCode.CODE_TO_STRING.get(
            self.exchange_segment, str(self.exchange_segment)
        )


@dataclass
class QuoteData:
    """
    Decoded Quote Packet (Response Code 4).

    Contains LTP + full trade snapshot.

    Binary layout (51 bytes, Little Endian):
      Bytes 0–7   : Response Header (response_code=4)
      Bytes 9–12  : LTP float32
      Bytes 13–14 : LTQ uint16 (Last Traded Quantity)
      Bytes 15–18 : LTT uint32
      Bytes 19–22 : Avg Trade Price float32
      Bytes 23–26 : Volume uint32
      Bytes 27–30 : Total Buy Qty uint32
      Bytes 31–34 : Total Sell Qty uint32
      Bytes 35–38 : Open float32
      Bytes 39–42 : Close float32
      Bytes 43–46 : High float32
      Bytes 47–50 : Low float32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#quote-packet
    """

    exchange_segment: int
    security_id: int
    ltp: float
    ltq: int              # Last Traded Quantity
    ltt: int              # Last Traded Time (epoch seconds)
    avg_trade_price: float
    volume: int
    total_buy_qty: int
    total_sell_qty: int
    open: float
    close: float
    high: float
    low: float
    exchange_segment_str: str = ""

    def __post_init__(self) -> None:
        self.exchange_segment_str = ExchangeSegmentCode.CODE_TO_STRING.get(
            self.exchange_segment, str(self.exchange_segment)
        )


@dataclass
class OIData:
    """
    Decoded OI Data Packet (Response Code 5).

    Received alongside Quote data for derivative contracts.

    Binary layout (13 bytes, Little Endian):
      Bytes 0–7  : Response Header (response_code=5)
      Bytes 9–12 : OI as uint32

    Source: https://dhanhq.co/docs/v2/live-market-feed/#oi-data
    """

    exchange_segment: int
    security_id: int
    oi: int
    exchange_segment_str: str = ""

    def __post_init__(self) -> None:
        self.exchange_segment_str = ExchangeSegmentCode.CODE_TO_STRING.get(
            self.exchange_segment, str(self.exchange_segment)
        )


@dataclass
class MarketDepthEntry:
    """One level of bid or ask in the market depth."""
    price: float
    quantity: int
    orders: int


@dataclass
class FullData:
    """
    Decoded Full Packet (Response Code 8).

    Quote data + 5-level market depth (bids + asks).

    Binary layout (163 bytes, Little Endian):
      Bytes 0–7    : Response Header (response_code=8)
      Bytes 9–12   : LTP float32
      Bytes 13–14  : LTQ uint16
      Bytes 15–18  : LTT uint32
      Bytes 19–22  : Avg Trade Price float32
      Bytes 23–26  : Volume uint32
      Bytes 27–30  : Total Buy Qty uint32
      Bytes 31–34  : Total Sell Qty uint32
      Bytes 35–38  : Open float32
      Bytes 39–42  : Close float32
      Bytes 43–46  : High float32
      Bytes 47–50  : Low float32
      Bytes 51–54  : OI uint32
      Bytes 55–58  : OI Day High uint32
      Bytes 59–62  : OI Day Low uint32
      Bytes 63–162 : Market Depth (100 bytes = 5 bid + 5 ask levels)
        Each level (20 bytes): price(4) qty(4) orders(2) padding(2) ...

    Source: https://dhanhq.co/docs/v2/live-market-feed/#full-packet
    """

    exchange_segment: int
    security_id: int
    ltp: float
    ltq: int
    ltt: int
    avg_trade_price: float
    volume: int
    total_buy_qty: int
    total_sell_qty: int
    open: float
    close: float
    high: float
    low: float
    oi: int
    oi_day_high: int
    oi_day_low: int
    bids: list[MarketDepthEntry] = field(default_factory=list)
    asks: list[MarketDepthEntry] = field(default_factory=list)
    exchange_segment_str: str = ""

    def __post_init__(self) -> None:
        self.exchange_segment_str = ExchangeSegmentCode.CODE_TO_STRING.get(
            self.exchange_segment, str(self.exchange_segment)
        )


# Union type alias used in callback signatures
TickData = TickerData | QuoteData | FullData | OIData | PrevCloseData
