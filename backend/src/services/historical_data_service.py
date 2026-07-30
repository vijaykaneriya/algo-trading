"""
services/historical_data_service.py

HistoricalDataService — the single, reusable interface for downloading
historical OHLCV candles. Every technical indicator and strategy built
in later steps will consume candles through this service.

Responsibilities:
  - Validate request parameters (symbol, interval, date range)
  - Retry transient failures (network errors, 5xx, rate limits) with
    exponential backoff
  - Log the lifecycle of every download (start, completion, candle count,
    errors) without ever logging credentials
  - Return strongly typed Candle objects

Depends only on the HistoricalDataRepository abstraction (Dependency
Inversion) — it has no knowledge of Dhan or any other specific provider.

What this service does NOT do:
  - No technical indicators (EMA / RSI / MACD / VWAP)
  - No strategy logic
  - No trading (paper or live)
  - No persistence
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from loguru import logger

from src.core.exceptions import ValidationError
from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.interfaces.historical_data_repository import HistoricalDataRepository
from src.infrastructure.dhan.exceptions import (
    DhanAuthError,
    DhanNetworkError,
    DhanRateLimitError,
    DhanServerError,
)

_MAX_INTRADAY_RANGE_DAYS = 90  # Dhan's documented limit per intraday request


@dataclass(frozen=True)
class HistoricalDataConfig:
    """Retry policy for HistoricalDataService. Built from Settings in the DI layer."""

    retry_max_attempts: int = 3
    retry_base_delay: float = 1.0
    retry_max_delay: float = 10.0


class HistoricalDataService:
    """
    Downloads historical OHLCV candles for a single instrument.

    Usage:
        service = HistoricalDataService(repository, config)
        candles = await service.get_history(
            symbol="13", exchange="IDX_I", interval=CandleInterval.FIVE_MINUTE,
            from_date=datetime(2024, 1, 1), to_date=datetime(2024, 1, 10),
        )
    """

    def __init__(
        self,
        repository: HistoricalDataRepository,
        config: HistoricalDataConfig | None = None,
    ) -> None:
        self._repository = repository
        self._config = config or HistoricalDataConfig()

    async def get_history(
        self,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        from_date: datetime,
        to_date: datetime,
    ) -> list[Candle]:
        symbol = symbol.strip()
        exchange = exchange.strip().upper()
        from_date = _ensure_utc(from_date)
        to_date = _ensure_utc(to_date)

        self._validate(symbol=symbol, exchange=exchange, interval=interval, from_date=from_date, to_date=to_date)

        logger.info(
            f"HistoricalDataService: download started | symbol={symbol} exchange={exchange} "
            f"interval={interval.value} from={from_date.date()} to={to_date.date()}"
        )

        last_error: Exception
        for attempt in range(1, self._config.retry_max_attempts + 1):
            try:
                candles = await self._repository.fetch_candles(
                    symbol=symbol,
                    exchange=exchange,
                    interval=interval,
                    from_date=from_date,
                    to_date=to_date,
                )
            except ValueError as exc:
                # Non-transient — e.g. an exchange this module can't resolve.
                logger.error(f"HistoricalDataService: invalid request | error={exc}")
                raise ValidationError(str(exc)) from exc
            except DhanAuthError:
                logger.error("HistoricalDataService: authentication failed — check DHAN_ACCESS_TOKEN")
                raise
            except (DhanNetworkError, DhanServerError, DhanRateLimitError) as exc:
                last_error = exc
                if attempt == self._config.retry_max_attempts:
                    logger.error(
                        f"HistoricalDataService: download failed after {attempt} attempt(s) | error={exc}"
                    )
                    raise
                delay = min(
                    self._config.retry_base_delay * (2 ** (attempt - 1)),
                    self._config.retry_max_delay,
                )
                logger.warning(
                    f"HistoricalDataService: transient error on attempt {attempt}/"
                    f"{self._config.retry_max_attempts} — retrying in {delay:.1f}s | error={exc}"
                )
                await asyncio.sleep(delay)
                continue
            else:
                logger.info(
                    f"HistoricalDataService: download completed | symbol={symbol} "
                    f"interval={interval.value} candles_received={len(candles)}"
                )
                return candles

        raise last_error  # pragma: no cover — loop always returns or raises above

    def _validate(
        self,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        from_date: datetime,
        to_date: datetime,
    ) -> None:
        if not symbol:
            raise ValidationError("symbol is required")

        if not exchange:
            raise ValidationError("exchange is required")

        if not isinstance(interval, CandleInterval):
            raise ValidationError(
                f"Invalid interval '{interval}'. Supported: {[i.value for i in CandleInterval]}"
            )

        if from_date > to_date:
            raise ValidationError(
                f"Invalid date range: from_date ({from_date.date()}) is after to_date ({to_date.date()})"
            )

        if interval.is_intraday and (to_date - from_date).days > _MAX_INTRADAY_RANGE_DAYS:
            raise ValidationError(
                f"Intraday date range too large: {(to_date - from_date).days} days "
                f"(max {_MAX_INTRADAY_RANGE_DAYS} days per request). Use interval='1d' for longer ranges."
            )


def _ensure_utc(value: datetime) -> datetime:
    """Attach UTC to naive datetimes so date-range comparisons never raise."""
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
