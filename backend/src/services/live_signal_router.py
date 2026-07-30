"""
services/live_signal_router.py

LiveSignalRouter — bridges the previously-unconnected Market Data ->
Candle Builder -> Indicator Engine -> Signal Engine hop of the pipeline
(confirmed disconnected in the orchestrator audit: CandleBuilder was
never instantiated anywhere in the app, MarketDataService.on_tick() was
wired only to a debug logger).

Reuses every existing component exactly as it already exists — no new
business logic:
  - infrastructure/dhan/market_feed/tick_adapter.py::to_domain_tick()
    (already written, its own docstring even shows this exact wiring as
    the "typical" next step — this class is that step)
  - CandleBuilder.process_tick() / on_candle_complete()
  - IndicatorService.calculate_ema/calculate_rsi/calculate_vwap — the
    same pure functions GET /indicator/* already calls, just re-run over
    a maintained rolling window instead of a one-off historical download
  - SignalEngine.evaluate() — unchanged, still just evaluates data it's
    handed

The one thing this class owns that didn't exist before: a small rolling
candle-history buffer per symbol (bounded by max_candle_history), needed
because SignalEngine.evaluate() takes a full candle+indicator series, not
"here's one new candle." That buffer is pure aggregation state, not a
trading decision.

Opt-in only (see OrchestratorConfig.auto_wire_market_data) — constructing
this class has zero effect until something calls handle_tick(); the
Trading Orchestrator only does that if explicitly configured to.
"""

from loguru import logger

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.entities.timeframe import Timeframe
from src.infrastructure.dhan.market_feed.tick_adapter import to_domain_tick
from src.services.candle_builder import CandleBuilder
from src.services.indicator_service import IndicatorService
from src.services.signal_engine import SignalEngine


class LiveSignalRouter:
    def __init__(
        self,
        candle_builder: CandleBuilder,
        indicator_service: IndicatorService,
        signal_engine: SignalEngine,
        *,
        timeframe: Timeframe,
        strategy_names: list[str],
        ema_fast_period: int,
        ema_slow_period: int,
        rsi_period: int,
        max_candle_history: int,
    ) -> None:
        self._candle_builder = candle_builder
        self._indicator_service = indicator_service
        self._signal_engine = signal_engine
        self._timeframe = timeframe
        self._interval = CandleInterval(timeframe.value)  # same string values for every Timeframe SignalEngine actually supports
        self._strategy_names = strategy_names
        self._ema_fast_period = ema_fast_period
        self._ema_slow_period = ema_slow_period
        self._rsi_period = rsi_period
        self._max_candle_history = max_candle_history
        self._candle_history: dict[str, list[Candle]] = {}
        candle_builder.on_candle_complete(self._on_candle_complete)

    def handle_tick(self, raw_tick) -> None:
        """Register directly with MarketDataService.on_tick() — see TradingOrchestrator._wire_market_data_pipeline()."""
        try:
            tick = to_domain_tick(raw_tick)
        except Exception as exc:
            logger.error(f"LiveSignalRouter: to_domain_tick failed: {exc}")
            return
        if tick is None:
            return  # OI/PrevClose packets carry no trade — CandleBuilder has nothing to do with those
        try:
            self._candle_builder.process_tick(tick)
        except Exception as exc:
            logger.error(f"LiveSignalRouter: process_tick failed for {tick.symbol}: {exc}")

    def _on_candle_complete(self, symbol: str, timeframe: Timeframe, candle: Candle) -> None:
        if timeframe is not self._timeframe:
            return  # CandleBuilder may be tracking other timeframes too — only act on the one this router evaluates

        history = self._candle_history.setdefault(symbol, [])
        history.append(candle)
        if len(history) > self._max_candle_history:
            del history[: len(history) - self._max_candle_history]
        if len(history) < 2:
            return  # SignalEngine.evaluate() requires at least 2 closed candles

        try:
            ema_fast = self._indicator_service.calculate_ema(history, period=self._ema_fast_period)
            ema_slow = self._indicator_service.calculate_ema(history, period=self._ema_slow_period)
            rsi = self._indicator_service.calculate_rsi(history, period=self._rsi_period)
            vwap = self._indicator_service.calculate_vwap(history)
        except Exception as exc:
            logger.error(f"LiveSignalRouter: indicator computation failed for {symbol}: {exc}")
            return

        for strategy_name in self._strategy_names:
            try:
                self._signal_engine.evaluate(
                    strategy_name=strategy_name,
                    symbol=symbol,
                    timeframe=self._interval,
                    candles=history,
                    ema_fast=ema_fast,
                    ema_slow=ema_slow,
                    rsi=rsi,
                    vwap=vwap,
                )
            except Exception as exc:
                logger.error(f"LiveSignalRouter: evaluate('{strategy_name}') failed for {symbol}: {exc}")
