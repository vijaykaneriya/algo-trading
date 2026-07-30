"""
services/market_health_analyzer.py

MarketHealthAnalyzer — independent diagnostic signals about the current
candle relative to recent history: gap, range expansion/contraction,
volume participation, short-term price stability, and whether recent
price action is confirming (not contradicting) the trend TrendAnalyzer
already determined. Pure arithmetic over the same candle series every
other analyzer sees — no new data dependency.

Gap detection groups candles by IST calendar date (via context_time_utils.ist_date)
to find "today's first candle" vs "the previous trading day's last
candle" — this only works when the lookback window actually spans at
least two distinct trading days (see ContextConfiguration.lookback_days);
with a single day of candles in view, gap_direction is honestly NONE
rather than guessed.

market_breadth is never set here (stays None) — see
domain/entities/market_health.py for why.
"""

import statistics

from src.domain.entities.candle import Candle
from src.domain.entities.market_health import GapDirection, MarketHealth, RangeState, VolumeParticipation
from src.domain.entities.market_trend import TrendDirection
from src.services.context_configuration import ContextConfiguration
from src.services.context_time_utils import ist_date


class MarketHealthAnalyzer:
    def analyze(self, candles: list[Candle], trend: TrendDirection, config: ContextConfiguration) -> MarketHealth:
        gap_percent, gap_direction = self._analyze_gap(candles, config)
        range_state = self._analyze_range(candles, config)
        volume_participation = self._analyze_volume(candles, config)
        price_stable = self._analyze_stability(candles, config)
        trend_continuation = self._analyze_trend_continuation(candles, trend, config)

        return MarketHealth(
            gap_percent=gap_percent,
            gap_direction=gap_direction,
            range_state=range_state,
            volume_participation=volume_participation,
            price_stable=price_stable,
            trend_continuation=trend_continuation,
        )

    def _analyze_gap(self, candles: list[Candle], config: ContextConfiguration) -> tuple[float, GapDirection]:
        if len(candles) < 2:
            return 0.0, GapDirection.NONE

        by_date: dict = {}
        for candle in candles:
            by_date.setdefault(ist_date(candle.timestamp), []).append(candle)
        distinct_dates = sorted(by_date.keys())
        if len(distinct_dates) < 2:
            return 0.0, GapDirection.NONE

        previous_day_close = by_date[distinct_dates[-2]][-1].close
        today_open = by_date[distinct_dates[-1]][0].open
        if previous_day_close == 0:
            return 0.0, GapDirection.NONE

        gap_percent = (today_open - previous_day_close) / previous_day_close * 100
        if abs(gap_percent) < config.health_gap_significant_percent:
            return gap_percent, GapDirection.NONE
        return gap_percent, (GapDirection.UP if gap_percent > 0 else GapDirection.DOWN)

    def _analyze_range(self, candles: list[Candle], config: ContextConfiguration) -> RangeState:
        window = candles[-config.health_range_lookback :]
        if len(window) < 2:
            return RangeState.NORMAL

        ranges = [c.high - c.low for c in window]
        average_range = sum(ranges) / len(ranges)
        current_range = ranges[-1]
        if average_range == 0:
            return RangeState.NORMAL

        if current_range >= average_range * config.health_range_expansion_multiplier:
            return RangeState.EXPANSION
        if current_range <= average_range * config.health_range_contraction_multiplier:
            return RangeState.CONTRACTION
        return RangeState.NORMAL

    def _analyze_volume(self, candles: list[Candle], config: ContextConfiguration) -> VolumeParticipation:
        window = candles[-config.health_volume_lookback :]
        if len(window) < 2:
            return VolumeParticipation.NORMAL

        volumes = [c.volume for c in window]
        average_volume = sum(volumes) / len(volumes)
        current_volume = volumes[-1]
        if average_volume == 0:
            return VolumeParticipation.NORMAL

        if current_volume >= average_volume * config.health_volume_high_multiplier:
            return VolumeParticipation.HIGH
        if current_volume <= average_volume * config.health_volume_low_multiplier:
            return VolumeParticipation.LOW
        return VolumeParticipation.NORMAL

    def _analyze_stability(self, candles: list[Candle], config: ContextConfiguration) -> bool:
        window = candles[-(config.health_stability_lookback + 1) :]
        if len(window) < 3:
            return True

        returns = []
        for previous, current in zip(window, window[1:]):
            if previous.close != 0:
                returns.append((current.close - previous.close) / previous.close * 100)
        if len(returns) < 2:
            return True

        return statistics.pstdev(returns) <= config.health_stability_max_stdev_percent

    def _analyze_trend_continuation(
        self, candles: list[Candle], trend: TrendDirection, config: ContextConfiguration
    ) -> bool:
        lookback = min(config.health_stability_lookback, len(candles) - 1)
        if lookback < 1:
            return True

        recent_move = candles[-1].close - candles[-1 - lookback].close

        if trend in (TrendDirection.STRONG_UPTREND, TrendDirection.WEAK_UPTREND):
            return recent_move >= 0
        if trend in (TrendDirection.STRONG_DOWNTREND, TrendDirection.WEAK_DOWNTREND):
            return recent_move <= 0
        return True  # SIDEWAYS has no direction to confirm or break
