"""
api/v1/schemas/dhan.py

Pydantic v2 response schemas for all Dhan API endpoints.

These schemas serve three purposes:
  1. Document the shape of every response in /docs (Swagger UI).
  2. Validate that Dhan actually returned the expected structure.
  3. Provide a typed contract between the service layer and the router.

All field names match the Dhan API response JSON exactly.
Source: https://dhanhq.co/docs/v2/
"""

from pydantic import BaseModel, Field


# ── Profile ───────────────────────────────────────────────────────


class ProfileResponse(BaseModel):
    """
    Response from GET /v2/profile.
    Use this to verify token validity and account status.
    Source: https://dhanhq.co/docs/v2/authentication/#user-profile
    """

    dhanClientId: str
    tokenValidity: str
    activeSegment: str
    ddpi: str
    mtf: str
    dataPlan: str
    dataValidity: str | None = None


# ── Holdings ──────────────────────────────────────────────────────


class HoldingItem(BaseModel):
    """Single holding entry from GET /v2/holdings."""

    exchange: str
    tradingSymbol: str
    securityId: str
    isin: str
    totalQty: float
    dpQty: float
    t1Qty: float
    availableQty: float
    collateralQty: float
    avgCostPrice: float


# ── Positions ─────────────────────────────────────────────────────


class PositionItem(BaseModel):
    """Single position entry from GET /v2/positions."""

    dhanClientId: str
    tradingSymbol: str
    securityId: str
    positionType: str          # LONG | SHORT | CLOSED
    exchangeSegment: str
    productType: str
    buyAvg: float
    buyQty: float
    costPrice: float
    sellAvg: float
    sellQty: float
    netQty: float
    realizedProfit: float
    unrealizedProfit: float
    rbiReferenceRate: float
    multiplier: int
    carryForwardBuyQty: float
    carryForwardSellQty: float
    carryForwardBuyValue: float
    carryForwardSellValue: float
    dayBuyQty: float
    daySellQty: float
    dayBuyValue: float
    daySellValue: float
    drvExpiryDate: str | None = None
    drvOptionType: str | None = None   # CALL | PUT | null
    drvStrikePrice: float | None = None
    crossCurrency: bool = False


# ── Fund Limit ────────────────────────────────────────────────────


class FundLimitResponse(BaseModel):
    """
    Response from GET /v2/fundlimit.
    Note: Dhan docs have a typo — field is 'availabelBalance' (one 'a').
    We map it directly to match the actual JSON key.
    Source: https://dhanhq.co/docs/v2/funds/#fund-limit
    """

    dhanClientId: str
    availabelBalance: float    # intentional typo — matches Dhan's JSON key
    sodLimit: float
    collateralAmount: float
    receiveableAmount: float
    utilizedAmount: float
    blockedPayoutAmount: float
    withdrawableBalance: float


# ── Orders ────────────────────────────────────────────────────────


class OrderItem(BaseModel):
    """Single order entry from GET /v2/orders."""

    dhanClientId: str
    orderId: str
    correlationId: str | None = None
    orderStatus: str
    transactionType: str       # BUY | SELL
    exchangeSegment: str
    productType: str
    orderType: str
    validity: str
    tradingSymbol: str | None = None
    securityId: str
    quantity: float
    disclosedQuantity: float
    price: float
    triggerPrice: float
    afterMarketOrder: bool
    boProfitValue: float
    boStopLossValue: float
    legName: str | None = None
    createTime: str | None = None
    updateTime: str | None = None
    exchangeTime: str | None = None
    drvExpiryDate: str | None = None
    drvOptionType: str | None = None
    drvStrikePrice: float | None = None
    omsErrorCode: str | None = None
    omsErrorDescription: str | None = None
    algoId: str | None = None
    remainingQuantity: float | None = None
    averageTradedPrice: float | None = None
    filledQty: float | None = None


# ── Historical Data ───────────────────────────────────────────────


class HistoricalDataResponse(BaseModel):
    """
    Response from POST /v2/charts/historical and POST /v2/charts/intraday.
    All arrays are parallel — index N of each array belongs to candle N.
    Source: https://dhanhq.co/docs/v2/historical-data/
    """

    open: list[float]
    high: list[float]
    low: list[float]
    close: list[float]
    volume: list[float]
    timestamp: list[int]
    open_interest: list[float] = Field(default_factory=list)


# ── Historical Data Request Bodies ───────────────────────────────


class DailyHistoricalRequest(BaseModel):
    """
    Request body for POST /v2/charts/historical (daily OHLCV candles).

    expiryCode: 0 for current expiry, 1 for next, etc. (F&O only).
    oi: Whether to include open interest data.
    """

    securityId: str
    exchangeSegment: str   # NSE_EQ | NSE_FNO | BSE_EQ | BSE_FNO | MCX_COMM etc.
    instrument: str        # EQUITY | FUTIDX | OPTIDX | FUTSTK | OPTSTK etc.
    expiryCode: int = 0
    oi: bool = False
    fromDate: str          # Format: YYYY-MM-DD
    toDate: str            # Format: YYYY-MM-DD


class IntradayHistoricalRequest(BaseModel):
    """
    Request body for POST /v2/charts/intraday.

    interval: Candle timeframe in minutes — 1, 5, 15, 25, or 60.
    Note: Maximum 90 days of data can be fetched per request.
    """

    securityId: str
    exchangeSegment: str
    instrument: str
    interval: str          # "1" | "5" | "15" | "25" | "60"
    oi: bool = False
    fromDate: str          # Format: YYYY-MM-DD HH:MM:SS
    toDate: str            # Format: YYYY-MM-DD HH:MM:SS


# ── Order Placement / Modification / Cancellation ──────────────────
# Source: https://dhanhq.co/docs/v2/orders/
# NOTE: these APIs require Dhan static-IP whitelisting to succeed.


class PlaceOrderRequest(BaseModel):
    """Request body for POST /v2/orders."""

    dhanClientId: str
    correlationId: str          # client-supplied idempotency reference — max 30 chars
    transactionType: str        # BUY | SELL
    exchangeSegment: str        # NSE_EQ | NSE_FNO | IDX_I | ...
    productType: str            # CNC | INTRADAY | MARGIN | MTF | CO | BO
    orderType: str              # LIMIT | MARKET | STOP_LOSS | STOP_LOSS_MARKET
    validity: str = "DAY"       # DAY | IOC
    securityId: str
    quantity: int
    disclosedQuantity: int = 0
    price: float = 0.0
    triggerPrice: float = 0.0
    afterMarketOrder: bool = False
    boProfitValue: float = 0.0
    boStopLossValue: float = 0.0


class OrderAck(BaseModel):
    """Response shape shared by place/modify/cancel — Dhan only echoes orderId + orderStatus."""

    orderId: str
    orderStatus: str


class ModifyOrderRequest(BaseModel):
    """Request body for PUT /v2/orders/{order-id}."""

    dhanClientId: str
    orderId: str
    orderType: str
    legName: str | None = None  # ENTRY_LEG | TARGET_LEG | STOP_LOSS_LEG — bracket orders only
    quantity: int | None = None
    price: float | None = None
    disclosedQuantity: int | None = None
    triggerPrice: float | None = None
    validity: str = "DAY"


class TradeBookItem(BaseModel):
    """Single fill from GET /v2/trades or GET /v2/trades/{order-id}."""

    dhanClientId: str
    orderId: str
    exchangeOrderId: str | None = None
    exchangeTradeId: str | None = None
    transactionType: str
    exchangeSegment: str
    productType: str
    orderType: str
    tradingSymbol: str | None = None
    securityId: str
    tradedQuantity: float
    tradedPrice: float
    createTime: str | None = None
    updateTime: str | None = None
    exchangeTime: str | None = None
    drvExpiryDate: str | None = None
    drvOptionType: str | None = None
    drvStrikePrice: float | None = None


# ── Option Chain (Step 10.5 — Instrument Selection Engine) ─────────
# Source: https://dhanhq.co/docs/v2/option-chain/
# Rate limit: one unique request every 3 seconds — see InstrumentCache,
# which is what keeps callers of DhanInstrumentProvider under that limit.


class ExpiryListRequest(BaseModel):
    """Request body for POST /v2/optionchain/expirylist."""

    UnderlyingScrip: int
    UnderlyingSeg: str  # e.g. "IDX_I"


class ExpiryListResponse(BaseModel):
    data: list[str]  # "YYYY-MM-DD" strings, exchange-reported — never hand-computed
    status: str


class OptionChainRequest(BaseModel):
    """Request body for POST /v2/optionchain."""

    UnderlyingScrip: int
    UnderlyingSeg: str
    Expiry: str  # "YYYY-MM-DD"


class OptionChainGreeks(BaseModel):
    delta: float
    theta: float
    gamma: float
    vega: float


class OptionChainLeg(BaseModel):
    """One side (ce or pe) of one strike."""

    security_id: int
    last_price: float
    oi: float
    volume: float
    implied_volatility: float
    greeks: OptionChainGreeks
    top_bid_price: float | None = None
    top_bid_quantity: float | None = None
    top_ask_price: float | None = None
    top_ask_quantity: float | None = None
    previous_close_price: float | None = None
    previous_oi: float | None = None
    previous_volume: float | None = None
    average_price: float | None = None


class OptionChainStrike(BaseModel):
    ce: OptionChainLeg | None = None
    pe: OptionChainLeg | None = None


class OptionChainData(BaseModel):
    last_price: float
    oc: dict[str, OptionChainStrike]  # keyed by strike price as a string, e.g. "25650.000000"


class OptionChainResponse(BaseModel):
    data: OptionChainData
    status: str
