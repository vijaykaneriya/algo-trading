"""
services/candle_builder.py

CandleBuilder — converts a live stream of ticks into completed OHLCV
candles, for one or more timeframes simultaneously, across any number of
instruments.

Why this design?
  - Single Responsibility: this class only aggregates ticks into candles.
    No indicator math (that's IndicatorService), no trading, no persistence.
  - Open/Closed: adding a new Timeframe means adding a member to the
    Timeframe enum (domain/entities/timeframe.py) — CandleBuilder's logic
    is timeframe-agnostic; it never branches on which timeframe it's
    building, it just asks Timeframe.bucket_start() where a tick belongs.
  - Dependency Inversion via callbacks: CandleBuilder never imports a
    consumer (a strategy, a database writer, a UI push channel). Callers
    register a callback with on_candle_complete(), the same pattern
    MarketDataService already uses for on_tick/on_connect/on_disconnect/
    on_error — CandleBuilder has zero knowledge of what happens to a
    completed candle. process_tick() also returns completed candles
    directly, which is what makes it straightforward to unit test by
    feeding it a list of sample ticks and asserting on the return value.

What this does NOT do:
  - No indicator calculation
  - No Dhan API calls — this is pure in-memory computation over Tick
    objects the caller already has (typically produced by
    infrastructure/dhan/market_feed/tick_adapter.py from
    MarketDataService's on_tick callback)
  - No persistence
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from loguru import logger

from src.domain.entities.candle import Candle
from src.domain.entities.tick import Tick
from src.domain.entities.timeframe import Timeframe

CandleCallback = Callable[[str, Timeframe, Candle], None]


@dataclass
class _OpenCandle:
    """Mutable in-progress candle state for one (symbol, timeframe) bucket."""

    bucket_start: datetime
    open_price: float
    open_ts: datetime
    high: float
    low: float
    close_price: float
    close_ts: datetime
    volume: float

    def to_candle(self) -> Candle:
        return Candle(
            timestamp=self.bucket_start,
            open=self.open_price,
            high=self.high,
            low=self.low,
            close=self.close_price,
            volume=self.volume,
        )


class CandleBuilder:
    """Aggregates live ticks into completed candles for a fixed set of timeframes."""

    def __init__(self, timeframes: list[Timeframe]) -> None:
        if not timeframes:
            raise ValueError("CandleBuilder requires at least one Timeframe")
        self._timeframes = list(dict.fromkeys(timeframes))  # de-dupe, keep order
        self._open: dict[tuple[str, Timeframe], _OpenCandle] = {}
        self._last_completed_bucket: dict[tuple[str, Timeframe], datetime] = {}
        self._last_tick: dict[str, Tick] = {}
        self._candle_callbacks: list[CandleCallback] = []

    def on_candle_complete(self, callback: CandleCallback) -> None:
        """Register a callback fired with (symbol, timeframe, candle) whenever a candle completes."""
        self._candle_callbacks.append(callback)

    def process_tick(self, tick: Tick) -> list[Candle]:
        """
        Feed one live tick into every tracked timeframe for its symbol.

        Returns the candles that completed as a direct result of this tick
        — usually empty (the tick just updated an in-progress candle), one
        entry per timeframe whose bucket just rolled over otherwise.
        on_candle_complete callbacks fire for the same candles.
        """
        if self._is_duplicate(tick):
            logger.debug(
                f"CandleBuilder: dropped duplicate tick | symbol={tick.symbol} "
                f"ts={tick.timestamp.isoformat()} price={tick.price}"
            )
            return []

        completed: list[Candle] = []
        for timeframe in self._timeframes:
            candle = self._process_for_timeframe(tick, timeframe)
            if candle is not None:
                completed.append(candle)

        self._last_tick[tick.symbol] = tick
        return completed

    def flush(self) -> list[Candle]:
        """
        Force-complete every currently open candle, across all symbols and
        timeframes — e.g. call this on market close or WebSocket disconnect
        so no in-progress candle is silently lost or left open forever.
        """
        completed: list[Candle] = []
        for key in list(self._open.keys()):
            symbol, timeframe = key
            open_candle = self._open.pop(key)
            candle = open_candle.to_candle()
            self._last_completed_bucket[key] = open_candle.bucket_start
            logger.info(
                f"CandleBuilder: candle force-completed (flush) | symbol={symbol} "
                f"timeframe={timeframe.value} open={candle.open} high={candle.high} "
                f"low={candle.low} close={candle.close} volume={candle.volume}"
            )
            self._emit(symbol, timeframe, candle)
            completed.append(candle)
        return completed

    def _process_for_timeframe(self, tick: Tick, timeframe: Timeframe) -> Candle | None:
        key = (tick.symbol, timeframe)
        bucket_start = timeframe.bucket_start(tick.timestamp)

        last_completed = self._last_completed_bucket.get(key)
        if last_completed is not None and bucket_start <= last_completed:
            logger.warning(
                f"CandleBuilder: out-of-order tick dropped | symbol={tick.symbol} "
                f"timeframe={timeframe.value} tick_bucket={bucket_start.isoformat()} "
                f"already_completed={last_completed.isoformat()}"
            )
            return None

        open_candle = self._open.get(key)

        if open_candle is None:
            self._open[key] = _new_open_candle(bucket_start, tick)
            logger.debug(
                f"CandleBuilder: new candle started | symbol={tick.symbol} "
                f"timeframe={timeframe.value} bucket={bucket_start.isoformat()}"
            )
            return None

        if bucket_start > open_candle.bucket_start:
            completed_candle = open_candle.to_candle()
            self._last_completed_bucket[key] = open_candle.bucket_start
            logger.info(
                f"CandleBuilder: candle completed | symbol={tick.symbol} "
                f"timeframe={timeframe.value} open={completed_candle.open} "
                f"high={completed_candle.high} low={completed_candle.low} "
                f"close={completed_candle.close} volume={completed_candle.volume}"
            )

            self._open[key] = _new_open_candle(bucket_start, tick)
            logger.debug(
                f"CandleBuilder: new candle started | symbol={tick.symbol} "
                f"timeframe={timeframe.value} bucket={bucket_start.isoformat()}"
            )

            self._emit(tick.symbol, timeframe, completed_candle)
            return completed_candle

        # bucket_start == open_candle.bucket_start: update in place.
        # High/low/volume are order-independent; open/close are picked by
        # comparing timestamps (not arrival order), so an out-of-order tick
        # within the same bucket still lands in the right slot.
        open_candle.high = max(open_candle.high, tick.price)
        open_candle.low = min(open_candle.low, tick.price)
        open_candle.volume += tick.volume
        if tick.timestamp < open_candle.open_ts:
            open_candle.open_price = tick.price
            open_candle.open_ts = tick.timestamp
        if tick.timestamp >= open_candle.close_ts:
            open_candle.close_price = tick.price
            open_candle.close_ts = tick.timestamp
        logger.debug(
            f"CandleBuilder: candle updated | symbol={tick.symbol} "
            f"timeframe={timeframe.value} bucket={open_candle.bucket_start.isoformat()} "
            f"price={tick.price} volume={tick.volume}"
        )
        return None

    def _is_duplicate(self, tick: Tick) -> bool:
        """
        Catches exact redelivery of the same tick (e.g. after a WebSocket
        reconnect resubscribe) by comparing against the single most recent
        tick seen for that symbol. Not exhaustive — a duplicate that
        arrives after other ticks in between is not caught — but that's
        the case that actually happens in practice, and avoiding an
        unbounded "seen ticks" set keeps memory use flat over a trading day.
        """
        previous = self._last_tick.get(tick.symbol)
        return previous is not None and previous == tick

    def _emit(self, symbol: str, timeframe: Timeframe, candle: Candle) -> None:
        for callback in self._candle_callbacks:
            try:
                callback(symbol, timeframe, candle)
            except Exception as exc:
                logger.error(f"CandleBuilder: on_candle_complete callback error: {exc}")


def _new_open_candle(bucket_start: datetime, tick: Tick) -> _OpenCandle:
    return _OpenCandle(
        bucket_start=bucket_start,
        open_price=tick.price,
        open_ts=tick.timestamp,
        high=tick.price,
        low=tick.price,
        close_price=tick.price,
        close_ts=tick.timestamp,
        volume=tick.volume,
    )
