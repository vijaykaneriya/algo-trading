"""
services/volatility_analyzer.py

VolatilityAnalyzer — classifies volatility from ATR expressed as a
percent of price (again via IndicatorService's existing calculate_atr(),
not reimplemented here), against four configurable thresholds.

external_reading is the spec's "architecture should allow future support
for VIX or ATR-based analysis" made concrete: analyze() accepts an
optional externally-supplied volatility percent (e.g. India VIX) and
uses it INSTEAD of computing ATR when provided. No VIX data source is
wired in this step (Dhan's index list would need a separate lookup this
step doesn't have a mandate to build) — the parameter exists and is
tested with a plain float today so that wiring one in later is an
argument at the call site, not a change to this class or its
thresholds.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.market_volatility import VolatilityLevel
from src.services.context_configuration import ContextConfiguration
from src.services.indicator_service import IndicatorService


class VolatilityAnalyzer:
    def __init__(self, indicator_service: IndicatorService) -> None:
        self._indicator_service = indicator_service

    def analyze(
        self, candles: list[Candle], config: ContextConfiguration, external_reading: float | None = None
    ) -> VolatilityLevel:
        if external_reading is not None:
            atr_percent = external_reading
        else:
            if len(candles) < config.volatility_atr_period + 1 or candles[-1].close == 0:
                return VolatilityLevel.NORMAL
            atr = self._indicator_service.calculate_atr(candles, config.volatility_atr_period)[-1].value
            atr_percent = atr / candles[-1].close * 100

        if atr_percent <= config.volatility_very_low_max_percent:
            return VolatilityLevel.VERY_LOW
        if atr_percent <= config.volatility_low_max_percent:
            return VolatilityLevel.LOW
        if atr_percent <= config.volatility_normal_max_percent:
            return VolatilityLevel.NORMAL
        if atr_percent <= config.volatility_high_max_percent:
            return VolatilityLevel.HIGH
        return VolatilityLevel.EXTREME
