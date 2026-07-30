"""
services/market_data_service.py

MarketDataService — the single, application-level interface for
Dhan Live Market Feed WebSocket data.

Responsibilities:
  - Connect to Dhan WebSocket with full auth (credentials in URL query params)
  - Subscribe / unsubscribe instruments (up to 100 per message, 5000 per connection)
  - Auto-reconnect with exponential backoff on unexpected disconnect
  - Parse incoming binary packets and emit typed TickData to registered callbacks
  - Graceful disconnect and shutdown
  - Log all connection events (never log credentials)

What this service does NOT do:
  - No business logic
  - No strategy
  - No EMA / RSI / VWAP / MACD
  - No database writes
  - No direct printing / stdout

Architecture note:
  Callbacks are used instead of a message queue or event bus at this stage.
  Future steps will replace callbacks with an event bus when the Angular
  dashboard or indicator engine requires it. The callback interface
  (on_tick, on_connect, on_disconnect, on_error) is stable.

Source: https://dhanhq.co/docs/v2/live-market-feed/
"""

import asyncio
import json
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

import websockets
import websockets.exceptions
from loguru import logger

from src.infrastructure.dhan.market_feed.models import (
    Instrument,
    RequestCode,
    ResponseCode,
    TickData,
)
from src.infrastructure.dhan.market_feed.parser import parse_packet


# ── Types for event callbacks ─────────────────────────────────────
# Callbacks can be sync or async — the service handles both.
TickCallback = Callable[[TickData], Any]
EventCallback = Callable[[str], Any]
ErrorCallback = Callable[[Exception], Any]


class ConnectionState(Enum):
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    RECONNECTING = auto()
    STOPPING = auto()


@dataclass
class MarketDataConfig:
    """
    Immutable configuration for MarketDataService.

    Built from Settings in the DI layer so the service itself
    never imports from config directly.
    """

    websocket_url: str          # wss://api-feed.dhan.co (base, no credentials)
    access_token: str           # JWT token (used in URL params, never logged)
    client_id: str              # Dhan client ID (used in URL params)
    reconnect_max_attempts: int = 10
    reconnect_base_delay: float = 1.0
    reconnect_max_delay: float = 60.0

    @property
    def authenticated_url(self) -> str:
        """
        Build the authenticated WebSocket URL.

        Format confirmed from docs:
          wss://api-feed.dhan.co?version=2&token=JWT&clientId=ID&authType=2

        Source: https://dhanhq.co/docs/v2/live-market-feed/#establishing-connection
        """
        return (
            f"{self.websocket_url}"
            f"?version=2"
            f"&token={self.access_token}"
            f"&clientId={self.client_id}"
            f"&authType=2"
        )


@dataclass
class MarketDataService:
    """
    Application-level service that manages the Dhan Live Market Feed connection.

    Usage:
        service = MarketDataService(config)
        service.on_tick(my_tick_handler)
        service.on_connect(my_connect_handler)
        await service.connect()
        await service.subscribe([Instrument("NSE_EQ", "13")], mode="ticker")
        # ... ticks flow to registered callbacks ...
        await service.disconnect()
    """

    config: MarketDataConfig
    _state: ConnectionState = field(default=ConnectionState.DISCONNECTED, init=False)
    _ws: Any = field(default=None, init=False)                      # websockets connection
    _listen_task: asyncio.Task | None = field(default=None, init=False)
    _subscriptions: dict[str, set[Instrument]] = field(            # mode -> instruments
        default_factory=lambda: {"ticker": set(), "quote": set(), "full": set()},
        init=False,
    )

    # ── Registered callbacks ──────────────────────────────────────
    _tick_callbacks: list[TickCallback] = field(default_factory=list, init=False)
    _connect_callbacks: list[EventCallback] = field(default_factory=list, init=False)
    _disconnect_callbacks: list[EventCallback] = field(default_factory=list, init=False)
    _error_callbacks: list[ErrorCallback] = field(default_factory=list, init=False)

    # ── Callback registration ─────────────────────────────────────

    def on_tick(self, callback: TickCallback) -> None:
        """Register a callback to receive tick data. Called on every parsed packet."""
        self._tick_callbacks.append(callback)

    def on_connect(self, callback: EventCallback) -> None:
        """Register a callback fired when the WebSocket connects."""
        self._connect_callbacks.append(callback)

    def on_disconnect(self, callback: EventCallback) -> None:
        """Register a callback fired when the WebSocket disconnects."""
        self._disconnect_callbacks.append(callback)

    def on_error(self, callback: ErrorCallback) -> None:
        """Register a callback fired on connection or parsing errors."""
        self._error_callbacks.append(callback)

    # ── State inspection ──────────────────────────────────────────

    @property
    def state(self) -> ConnectionState:
        return self._state

    @property
    def is_connected(self) -> bool:
        return self._state == ConnectionState.CONNECTED

    def get_subscriptions(self) -> dict[str, list[dict]]:
        return {
            mode: [i.to_dict() for i in instruments]
            for mode, instruments in self._subscriptions.items()
        }

    # ── Connect / Disconnect ──────────────────────────────────────

    async def connect(self) -> None:
        """
        Open the WebSocket connection to Dhan Live Market Feed.

        This starts the background listen loop. Call this once at startup.
        If already connected, this is a no-op.
        """
        if self._state in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            logger.info("MarketDataService: already connected or connecting — skipping")
            return

        self._state = ConnectionState.CONNECTING
        logger.info("MarketDataService: initiating connection | url=wss://api-feed.dhan.co [credentials in query params, not logged]")
        self._listen_task = asyncio.create_task(
            self._connection_loop(), name="market_data_listen"
        )

    async def disconnect(self) -> None:
        """
        Gracefully disconnect the WebSocket.

        Sends the official disconnect request code (12) before closing,
        then cancels the background listen task.

        Source: https://dhanhq.co/docs/v2/live-market-feed/#feed-disconnect
        """
        if self._state == ConnectionState.DISCONNECTED:
            logger.info("MarketDataService: already disconnected")
            return

        logger.info("MarketDataService: initiating graceful disconnect")
        self._state = ConnectionState.STOPPING

        # Send the official disconnect message before closing
        if self._ws is not None:
            try:
                await self._send_json({"RequestCode": RequestCode.DISCONNECT})
                await self._ws.close()
            except Exception as exc:
                logger.debug(f"MarketDataService: error during disconnect send: {exc}")

        # Cancel the listen task
        if self._listen_task and not self._listen_task.done():
            self._listen_task.cancel()
            try:
                await self._listen_task
            except asyncio.CancelledError:
                pass

        self._ws = None
        self._state = ConnectionState.DISCONNECTED
        logger.info("MarketDataService: disconnected")
        await self._emit_disconnect("manual_disconnect")

    # ── Subscribe / Unsubscribe ───────────────────────────────────

    async def subscribe(
        self,
        instruments: list[Instrument],
        mode: str = "ticker",
    ) -> None:
        """
        Subscribe to market data for given instruments.

        mode must be one of: 'ticker', 'quote', 'full'

        Request codes (confirmed from Annexure):
          ticker → 15, quote → 16, full → 17

        Dhan allows max 100 instruments per JSON message.
        This method automatically batches if len(instruments) > 100.

        Source: https://dhanhq.co/docs/v2/live-market-feed/#adding-instruments
        """
        if not self.is_connected:
            raise RuntimeError("Cannot subscribe — not connected. Call connect() first.")

        code = self._subscribe_code(mode)
        for batch in self._batch(instruments, 100):
            new_instruments = [i for i in batch if i not in self._subscriptions[mode]]
            if not new_instruments:
                continue

            payload = {
                "RequestCode": code,
                "InstrumentCount": len(new_instruments),
                "InstrumentList": [i.to_dict() for i in new_instruments],
            }
            await self._send_json(payload)
            self._subscriptions[mode].update(new_instruments)
            logger.info(
                f"MarketDataService: subscribed to {len(new_instruments)} instruments "
                f"| mode={mode} | total={len(self._subscriptions[mode])}"
            )

    async def unsubscribe(
        self,
        instruments: list[Instrument],
        mode: str = "ticker",
    ) -> None:
        """
        Unsubscribe from market data for given instruments.

        Request codes (confirmed from Annexure):
          ticker → 21, quote → 22, full → 23
        """
        if not self.is_connected:
            raise RuntimeError("Cannot unsubscribe — not connected.")

        code = self._unsubscribe_code(mode)
        to_remove = [i for i in instruments if i in self._subscriptions[mode]]
        if not to_remove:
            logger.debug("MarketDataService: no matching subscriptions to remove")
            return

        for batch in self._batch(to_remove, 100):
            payload = {
                "RequestCode": code,
                "InstrumentCount": len(batch),
                "InstrumentList": [i.to_dict() for i in batch],
            }
            await self._send_json(payload)

        for instrument in to_remove:
            self._subscriptions[mode].discard(instrument)

        logger.info(
            f"MarketDataService: unsubscribed {len(to_remove)} instruments "
            f"| mode={mode}"
        )

    # ── Internal: connection loop with exponential backoff ────────

    async def _connection_loop(self) -> None:
        """
        Main loop: connect, receive, reconnect on failure.

        Implements exponential backoff:
          delay = min(base * 2^attempt, max_delay)
        Stops when self._state is STOPPING.
        """
        attempt = 0

        while self._state not in (ConnectionState.STOPPING, ConnectionState.DISCONNECTED):
            try:
                await self._open_connection()
                attempt = 0  # reset backoff on successful connection
            except websockets.exceptions.InvalidStatus as exc:
                logger.error(f"MarketDataService: WebSocket rejected (HTTP {exc.response.status_code}) — check credentials")
                await self._emit_error(exc)
                break  # auth failure — don't retry
            except asyncio.CancelledError:
                break
            except Exception as exc:
                if self._state == ConnectionState.STOPPING:
                    break

                attempt += 1
                if attempt > self.config.reconnect_max_attempts:
                    logger.error(
                        f"MarketDataService: max reconnect attempts ({self.config.reconnect_max_attempts}) reached — giving up"
                    )
                    await self._emit_error(exc)
                    break

                delay = min(
                    self.config.reconnect_base_delay * (2 ** (attempt - 1)),
                    self.config.reconnect_max_delay,
                )
                self._state = ConnectionState.RECONNECTING
                logger.warning(
                    f"MarketDataService: disconnected (attempt {attempt}/{self.config.reconnect_max_attempts}) "
                    f"— reconnecting in {delay:.1f}s | error={exc}"
                )
                await self._emit_disconnect(f"reconnecting_attempt_{attempt}")
                await asyncio.sleep(delay)

        self._state = ConnectionState.DISCONNECTED
        logger.info("MarketDataService: connection loop exited")

    async def _open_connection(self) -> None:
        """
        Open one WebSocket connection, receive packets until closed.

        The Dhan server sends ping every 10s; the websockets library
        automatically responds with pong — no manual handling needed.

        Source: https://dhanhq.co/docs/v2/live-market-feed/#keeping-connection-alive
        """
        async with websockets.connect(
            self.config.authenticated_url,
            ping_interval=20,        # client-side keep-alive (supplements server ping)
            ping_timeout=30,
            close_timeout=10,
        ) as ws:
            self._ws = ws
            self._state = ConnectionState.CONNECTED
            logger.info("MarketDataService: connected to Dhan Live Market Feed")
            await self._emit_connect("connected")

            # Re-subscribe all instruments after reconnect
            await self._resubscribe_all()

            async for message in ws:
                if isinstance(message, bytes):
                    await self._handle_binary_message(message)
                else:
                    logger.debug(f"MarketDataService: unexpected text message: {message!r}")

        self._ws = None

    async def _resubscribe_all(self) -> None:
        """Re-send all active subscriptions after a reconnect."""
        for mode, instruments in self._subscriptions.items():
            if not instruments:
                continue
            code = self._subscribe_code(mode)
            for batch in self._batch(list(instruments), 100):
                payload = {
                    "RequestCode": code,
                    "InstrumentCount": len(batch),
                    "InstrumentList": [i.to_dict() for i in batch],
                }
                await self._send_json(payload)
            logger.info(
                f"MarketDataService: re-subscribed {len(instruments)} instruments | mode={mode}"
            )

    # ── Internal: packet handling ─────────────────────────────────

    async def _handle_binary_message(self, data: bytes) -> None:
        """Parse binary packet and dispatch to tick callbacks."""
        if len(data) < 1:
            return

        response_code = data[0]

        # Handle disconnect packet from server
        if response_code == ResponseCode.DISCONNECT:
            reason_code = int.from_bytes(data[8:10], "little") if len(data) >= 10 else 0
            logger.warning(
                f"MarketDataService: server-side disconnect | reason_code={reason_code} "
                f"(see https://dhanhq.co/docs/v2/annexure/#data-api-error)"
            )
            await self._emit_disconnect(f"server_disconnect_code_{reason_code}")
            return

        tick = parse_packet(data)
        if tick is not None:
            await self._emit_tick(tick)

    # ── Internal: send helpers ────────────────────────────────────

    async def _send_json(self, payload: dict) -> None:
        """Send a JSON message over the WebSocket."""
        if self._ws is None:
            raise RuntimeError("WebSocket is not connected")
        await self._ws.send(json.dumps(payload))

    # ── Internal: emit helpers ────────────────────────────────────

    async def _emit_tick(self, tick: TickData) -> None:
        for cb in self._tick_callbacks:
            try:
                result = cb(tick)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:
                logger.error(f"MarketDataService: tick callback error: {exc}")

    async def _emit_connect(self, reason: str) -> None:
        logger.info(f"MarketDataService: connected | reason={reason}")
        for cb in self._connect_callbacks:
            try:
                result = cb(reason)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:
                logger.error(f"MarketDataService: connect callback error: {exc}")

    async def _emit_disconnect(self, reason: str) -> None:
        for cb in self._disconnect_callbacks:
            try:
                result = cb(reason)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:
                logger.error(f"MarketDataService: disconnect callback error: {exc}")

    async def _emit_error(self, exc: Exception) -> None:
        logger.error(f"MarketDataService: error | {type(exc).__name__}: {exc}")
        for cb in self._error_callbacks:
            try:
                result = cb(exc)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as cb_exc:
                logger.error(f"MarketDataService: error callback itself raised: {cb_exc}")

    # ── Static helpers ────────────────────────────────────────────

    @staticmethod
    def _subscribe_code(mode: str) -> int:
        codes = {"ticker": RequestCode.TICKER_SUBSCRIBE,
                 "quote": RequestCode.QUOTE_SUBSCRIBE,
                 "full": RequestCode.FULL_SUBSCRIBE}
        if mode not in codes:
            raise ValueError(f"Invalid mode '{mode}'. Use: 'ticker', 'quote', 'full'")
        return codes[mode]

    @staticmethod
    def _unsubscribe_code(mode: str) -> int:
        codes = {"ticker": RequestCode.TICKER_UNSUBSCRIBE,
                 "quote": RequestCode.QUOTE_UNSUBSCRIBE,
                 "full": RequestCode.FULL_UNSUBSCRIBE}
        if mode not in codes:
            raise ValueError(f"Invalid mode '{mode}'. Use: 'ticker', 'quote', 'full'")
        return codes[mode]

    @staticmethod
    def _batch(items: list, size: int):
        for i in range(0, len(items), size):
            yield items[i:i + size]
