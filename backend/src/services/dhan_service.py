"""
services/dhan_service.py

Application-level Dhan service.

Why a service layer on top of DhanHttpClient?
  - The API layer (routers) must NEVER import from infrastructure directly.
    It would violate Clean Architecture — routers would depend on HTTP
    implementation details instead of application abstractions.
  - This service is the single, stable interface that all feature routers use.

Each public method maps to one Dhan API call.
All Dhan endpoint paths and request shapes are confirmed from:
  https://dhanhq.co/docs/v2/
"""

from typing import Any

from loguru import logger

from src.api.v1.schemas.dhan import (
    DailyHistoricalRequest,
    ExpiryListRequest,
    ExpiryListResponse,
    FundLimitResponse,
    HistoricalDataResponse,
    HoldingItem,
    IntradayHistoricalRequest,
    ModifyOrderRequest,
    OptionChainRequest,
    OptionChainResponse,
    OrderAck,
    OrderItem,
    PlaceOrderRequest,
    PositionItem,
    ProfileResponse,
    TradeBookItem,
)
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError


class DhanService:
    """
    Application-level service for all Dhan API interactions.

    Receives a DhanHttpClient via constructor injection.
    Public methods return typed Pydantic models — the router
    never touches raw dicts.
    """

    def __init__(self, client: DhanHttpClient) -> None:
        self._client = client

    # ── Profile ───────────────────────────────────────────────────

    async def get_profile(self) -> ProfileResponse:
        """
        Fetch user profile and verify token validity.

        Dhan endpoint: GET /v2/profile
        Use this as a connectivity/auth test before any other call.
        Source: https://dhanhq.co/docs/v2/authentication/#user-profile
        """
        data = await self._get("/profile")
        return ProfileResponse(**data)

    # ── Holdings ──────────────────────────────────────────────────

    async def get_holdings(self) -> list[HoldingItem]:
        """
        Retrieve all holdings (T+1 and delivered quantities).

        Dhan endpoint: GET /v2/holdings
        Source: https://dhanhq.co/docs/v2/portfolio/#holdings
        """
        data = await self._get("/holdings")
        # Dhan returns a list directly
        if isinstance(data, list):
            return [HoldingItem(**item) for item in data]
        return []

    # ── Positions ─────────────────────────────────────────────────

    async def get_positions(self) -> list[PositionItem]:
        """
        Retrieve all open positions for the day (including F&O carryforward).

        Dhan endpoint: GET /v2/positions
        Source: https://dhanhq.co/docs/v2/portfolio/#positions
        """
        data = await self._get("/positions")
        if isinstance(data, list):
            return [PositionItem(**item) for item in data]
        return []

    # ── Fund Limit ────────────────────────────────────────────────

    async def get_fund_limit(self) -> FundLimitResponse:
        """
        Retrieve account balance, margin utilised, collateral, etc.

        Dhan endpoint: GET /v2/fundlimit
        Source: https://dhanhq.co/docs/v2/funds/#fund-limit
        """
        data = await self._get("/fundlimit")
        return FundLimitResponse(**data)

    # ── Orders ────────────────────────────────────────────────────

    async def get_orders(self) -> list[OrderItem]:
        """
        Retrieve all orders placed today with their current status.

        Dhan endpoint: GET /v2/orders
        Source: https://dhanhq.co/docs/v2/orders/#order-book
        """
        data = await self._get("/orders")
        if isinstance(data, list):
            return [OrderItem(**item) for item in data]
        return []

    async def get_order_by_id(self, order_id: str) -> OrderItem:
        """
        Retrieve one order's current status by Dhan's order ID.

        Dhan endpoint: GET /v2/orders/{order-id}
        Source: https://dhanhq.co/docs/v2/orders/#get-order-by-id
        """
        data = await self._get(f"/orders/{order_id}")
        return OrderItem(**data)

    async def place_order(self, request: PlaceOrderRequest) -> OrderAck:
        """
        Place a live order. Requires Dhan static-IP whitelisting.

        Dhan endpoint: POST /v2/orders
        Source: https://dhanhq.co/docs/v2/orders/#order-placement

        Deliberately NOT retried by _post/_run_with_retry — a network
        timeout here doesn't tell you whether Dhan received and processed
        the order before the response was lost. Retrying blind risks a
        duplicate real order. Callers (DhanBroker) get the raw exception
        and decide what to do with full knowledge of the risk.
        """
        data = await self._post("/orders", body=request.model_dump())
        return OrderAck(**data)

    async def modify_order(self, order_id: str, request: ModifyOrderRequest) -> OrderAck:
        """
        Modify a resting order's price/quantity/trigger/validity.

        Dhan endpoint: PUT /v2/orders/{order-id}
        Source: https://dhanhq.co/docs/v2/orders/#order-modification
        """
        data = await self._put(f"/orders/{order_id}", body=request.model_dump(exclude_none=True))
        return OrderAck(**data)

    async def cancel_order(self, order_id: str) -> OrderAck:
        """
        Cancel a resting (unfilled or partially filled) order.

        Dhan endpoint: DELETE /v2/orders/{order-id}
        Source: https://dhanhq.co/docs/v2/orders/#order-cancellation
        """
        data = await self._delete(f"/orders/{order_id}")
        return OrderAck(**data)

    async def get_trade_book(self) -> list[TradeBookItem]:
        """
        Retrieve every fill for today.

        Dhan endpoint: GET /v2/trades
        Source: https://dhanhq.co/docs/v2/orders/#trade-book
        """
        data = await self._get("/trades")
        if isinstance(data, list):
            return [TradeBookItem(**item) for item in data]
        return []

    # ── Option Chain (Step 10.5) ────────────────────────────────────

    async def get_expiry_list(self, request: ExpiryListRequest) -> ExpiryListResponse:
        """
        Every available expiry date for an underlying — exchange-reported,
        never hand-computed (weekly expiry weekday has changed before and
        will again; this is why ExpiryResolver never hardcodes a weekday).

        Dhan endpoint: POST /v2/optionchain/expirylist
        Source: https://dhanhq.co/docs/v2/option-chain/
        """
        data = await self._post("/optionchain/expirylist", body=request.model_dump())
        return ExpiryListResponse(**data)

    async def get_option_chain(self, request: OptionChainRequest) -> OptionChainResponse:
        """
        Full option chain for one expiry — includes the underlying's live
        last_price AND a real security_id per strike/leg, straight from
        Dhan, with no instrument-master lookup needed on this codebase's side.

        Dhan endpoint: POST /v2/optionchain
        Rate limit: one unique request every 3 seconds (Dhan-enforced) —
        callers should go through InstrumentCache, not call this directly
        on every tick.
        Source: https://dhanhq.co/docs/v2/option-chain/
        """
        data = await self._post("/optionchain", body=request.model_dump())
        return OptionChainResponse(**data)

    # ── Historical Data ───────────────────────────────────────────

    async def get_daily_historical(
        self, request: DailyHistoricalRequest
    ) -> HistoricalDataResponse:
        """
        Fetch daily OHLCV candles for any instrument.
        Data is available back to the instrument's inception date.

        Dhan endpoint: POST /v2/charts/historical
        Source: https://dhanhq.co/docs/v2/historical-data/#daily-historical-data
        """
        data = await self._post("/charts/historical", body=request.model_dump())
        return HistoricalDataResponse(**data)

    async def get_intraday_historical(
        self, request: IntradayHistoricalRequest
    ) -> HistoricalDataResponse:
        """
        Fetch intraday OHLCV candles (1, 5, 15, 25, or 60 min).
        Maximum 90 days of data per request.

        Dhan endpoint: POST /v2/charts/intraday
        Source: https://dhanhq.co/docs/v2/historical-data/#intraday-historical-data
        """
        data = await self._post("/charts/intraday", body=request.model_dump())
        return HistoricalDataResponse(**data)

    # ── Internal primitives ───────────────────────────────────────

    async def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        try:
            return await self._client.get(path, params=params)
        except (DhanAPIError, DhanNetworkError):
            raise
        except Exception as exc:
            logger.exception(f"Unexpected error calling Dhan GET {path}")
            raise DhanNetworkError(str(exc)) from exc

    async def _post(
        self,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> Any:
        try:
            return await self._client.post(path, body=body)
        except (DhanAPIError, DhanNetworkError):
            raise
        except Exception as exc:
            logger.exception(f"Unexpected error calling Dhan POST {path}")
            raise DhanNetworkError(str(exc)) from exc

    async def _put(
        self,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> Any:
        try:
            return await self._client.put(path, body=body)
        except (DhanAPIError, DhanNetworkError):
            raise
        except Exception as exc:
            logger.exception(f"Unexpected error calling Dhan PUT {path}")
            raise DhanNetworkError(str(exc)) from exc

    async def _delete(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        try:
            return await self._client.delete(path, params=params)
        except (DhanAPIError, DhanNetworkError):
            raise
        except Exception as exc:
            logger.exception(f"Unexpected error calling Dhan DELETE {path}")
            raise DhanNetworkError(str(exc)) from exc
