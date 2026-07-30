"""
services/market_context_data_provider.py

MarketContextDataProvider — the "Live Market" input side of the spec's
execution flow: fetches a rolling lookback window of real candles for
the configured underlying via HistoricalDataService (Step 5's existing,
unmodified public get_history() method), with its own small TTL cache so
a ContextMonitor tick every context_interval_seconds doesn't re-download
the same window from Dhan every time.

Owns its own DhanHttpClient/DhanService/HistoricalDataService, exactly
the same reasoning and lifecycle (start()/stop(), idempotent, no network
call until first real use) as DhanInstrumentProvider (Step 10.5) and
DhanBroker (Step 12): MarketContextEngine is a module-level singleton
built at import time, before app.state.dhan_client exists.

Why polling historical candles instead of a live tick-built candle
series (a second CandleBuilder + WebSocket subscription, the way
ScannerMarketDataAdapter sources ticks in Step 10.6)? A regime/context
engine's analyzers (EMA-21, ATR-14, a 10-period ROC, gap-vs-previous-day)
need a real multi-session lookback window to mean anything at all — a
live-only candle series starts EMPTY every process restart and would
need hours to accumulate enough history, whereas polling
HistoricalDataService returns a materially complete window immediately,
every time, market hours or not. The tradeoff is genuinely honest: the
newest candle can lag by up to candle_cache_ttl_seconds / the underlying
API's own latency, not tick-fresh — acceptable for a component that
re-evaluates every context_interval_seconds (default 30s), not every
tick.
"""

from datetime import datetime, timedelta, timezone

from loguru import logger

from src.domain.entities.candle import Candle
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.historical_data_repository import DhanHistoricalDataRepository
from src.services.context_configuration import ContextConfiguration
from src.services.dhan_service import DhanService
from src.services.historical_data_service import HistoricalDataService


class MarketContextDataProvider:
    def __init__(self, dhan_config: DhanConfig) -> None:
        self._client = DhanHttpClient(dhan_config)
        self._service = DhanService(self._client)
        self._historical_data_service = HistoricalDataService(DhanHistoricalDataRepository(self._service))
        self._is_started = False

        self._cached_candles: list[Candle] | None = None
        self._cached_at: datetime | None = None

    async def start(self) -> None:
        if self._is_started:
            return
        await self._client.start()
        self._is_started = True
        logger.info("MarketContextDataProvider: connected")

    async def stop(self) -> None:
        if not self._is_started:
            return
        await self._client.stop()
        self._is_started = False
        logger.info("MarketContextDataProvider: disconnected")

    async def get_recent_candles(self, config: ContextConfiguration) -> list[Candle]:
        now = datetime.now(timezone.utc)
        if self._cached_candles is not None and self._cached_at is not None:
            if (now - self._cached_at).total_seconds() < config.candle_cache_ttl_seconds:
                return self._cached_candles

        from_date = now - timedelta(days=config.lookback_days)
        candles = await self._historical_data_service.get_history(
            symbol=config.underlying_security_id,
            exchange=config.underlying_exchange,
            interval=config.candle_interval,
            from_date=from_date,
            to_date=now,
        )
        self._cached_candles = candles
        self._cached_at = now
        return candles

    def invalidate_cache(self) -> None:
        self._cached_candles = None
        self._cached_at = None
