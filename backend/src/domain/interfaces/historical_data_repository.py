"""
domain/interfaces/historical_data_repository.py

Abstract contract for fetching historical OHLCV candles from any
market data provider.

Why an interface here?
  - HistoricalDataService (application layer) depends on this abstraction,
    not on DhanHttpClient/DhanService directly (Dependency Inversion).
  - A future provider (or a cached/database-backed repository) can be
    swapped in without touching the service or the API layer.
"""

from abc import ABC, abstractmethod
from datetime import datetime

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval


class HistoricalDataRepository(ABC):
    """Contract for retrieving historical candles for a single instrument."""

    @abstractmethod
    async def fetch_candles(
        self,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        from_date: datetime,
        to_date: datetime,
    ) -> list[Candle]:
        """
        Fetch OHLCV candles for one instrument over a date range.

        Implementations must return candles ordered oldest → newest and
        raise the provider-agnostic errors the service layer expects
        (see src.core.exceptions / src.infrastructure.dhan.exceptions).
        """
        raise NotImplementedError
