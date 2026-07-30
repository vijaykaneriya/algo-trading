"""
services/context_scorer.py

ContextScorer — combines every analyzer's classification into one 0-100
ContextScore, and separately derives the coarser ContextStatus a
strategy actually gates on. Same design language as CandidateScorer
(Step 10.6): each factor is normalized to 0-100 via a *structural*
formula (ordinal position, distance-from-center), not a hardcoded
per-value point table, and only the five category WEIGHTS plus the
score/status band boundaries are configuration (ContextConfiguration).

Trend and momentum are scored by DISTANCE FROM NEUTRAL/SIDEWAYS, not by
direction — a strong downtrend scores exactly as high as a strong
uptrend. This is a deliberate, direction-agnostic interpretation of
"good market conditions": a market with clear directional conviction
(either way) is more tradeable than a choppy, directionless one, and the
spec requires this engine to be "reusable by any strategy," including
ones that trade the downside. Bullish or bearish bias belongs in a
strategy's own logic, never in this shared context score — set
weight_trend/weight_momentum to 0 via POST /context/config to remove
this interpretation entirely if a deployment disagrees with it.

Volatility is scored by distance from NORMAL (the middle state) — both
VERY_LOW (dead, illiquid-feeling) and EXTREME (unstable) score worse
than NORMAL or the adjacent LOW/HIGH states.

Trading window and market health ARE directionally scored (ALLOWED is
simply better than BLOCKED; a gap-free, normal-volume, stable, trend-
confirming session is simply healthier) — these two are legitimately
asymmetric, unlike trend/momentum.
"""

from src.domain.entities.context_score import ContextScore, ContextScoreLabel, ContextStatus
from src.domain.entities.market_health import GapDirection, MarketHealth, RangeState, VolumeParticipation
from src.domain.entities.market_momentum import MomentumState
from src.domain.entities.market_session import TradingWindowStatus
from src.domain.entities.market_trend import TrendDirection
from src.domain.entities.market_volatility import VolatilityLevel
from src.services.context_configuration import ContextConfiguration

_TREND_ORDER = list(TrendDirection)
_MOMENTUM_ORDER = list(MomentumState)
_VOLATILITY_ORDER = list(VolatilityLevel)
_TRADING_WINDOW_ORDER = list(TradingWindowStatus)  # ALLOWED, CAUTION, BLOCKED — declared in that order


class ContextScorer:
    def score(
        self,
        trend: TrendDirection,
        volatility: VolatilityLevel,
        momentum: MomentumState,
        market_health: MarketHealth,
        trading_window: TradingWindowStatus,
        config: ContextConfiguration,
    ) -> ContextScore:
        breakdown = {
            "trend": self._distance_from_center_score(trend, _TREND_ORDER, favor_extremes=True),
            "volatility": self._distance_from_center_score(volatility, _VOLATILITY_ORDER, favor_extremes=False),
            "momentum": self._distance_from_center_score(momentum, _MOMENTUM_ORDER, favor_extremes=True),
            "market_health": self._health_score(market_health, config),
            "trading_window": self._trading_window_score(trading_window),
        }
        weights = {
            "trend": config.weight_trend,
            "volatility": config.weight_volatility,
            "momentum": config.weight_momentum,
            "market_health": config.weight_health,
            "trading_window": config.weight_trading_window,
        }

        total_weight = sum(weights.values())
        if total_weight <= 0:
            total_weight = len(weights)
            weights = dict.fromkeys(weights, 1.0)

        value = round(sum(weights[k] * breakdown[k] for k in breakdown) / total_weight, 2)
        return ContextScore(value=value, label=self._label(value, config), breakdown=breakdown)

    def derive_status(self, score: ContextScore, config: ContextConfiguration) -> ContextStatus:
        if score.value >= config.status_favorable_min_score:
            return ContextStatus.FAVORABLE
        if score.value <= config.status_unfavorable_max_score:
            return ContextStatus.UNFAVORABLE
        return ContextStatus.NEUTRAL

    @staticmethod
    def _distance_from_center_score(member, ordered_members: list, favor_extremes: bool) -> float:
        index = ordered_members.index(member)
        center = (len(ordered_members) - 1) / 2
        if center == 0:
            return 100.0
        distance_ratio = abs(index - center) / center
        return round((distance_ratio if favor_extremes else (1 - distance_ratio)) * 100, 2)

    @staticmethod
    def _trading_window_score(window: TradingWindowStatus) -> float:
        index = _TRADING_WINDOW_ORDER.index(window)
        return round((1 - index / (len(_TRADING_WINDOW_ORDER) - 1)) * 100, 2)

    @staticmethod
    def _health_score(health: MarketHealth, config: ContextConfiguration) -> float:
        if health.gap_direction == GapDirection.NONE:
            gap_score = 100.0
        else:
            divisor = max(config.health_gap_score_divisor, 0.0001)
            gap_score = max(0.0, 100 - abs(health.gap_percent) / divisor * 100)

        range_score = 100.0 if health.range_state == RangeState.NORMAL else 50.0
        volume_score = 100.0 if health.volume_participation == VolumeParticipation.NORMAL else 50.0
        stability_score = 100.0 if health.price_stable else 50.0
        continuation_score = 100.0 if health.trend_continuation else 50.0

        return round((gap_score + range_score + volume_score + stability_score + continuation_score) / 5, 2)

    @staticmethod
    def _label(value: float, config: ContextConfiguration) -> ContextScoreLabel:
        if value <= config.score_poor_max:
            return ContextScoreLabel.POOR
        if value <= config.score_average_max:
            return ContextScoreLabel.AVERAGE
        if value <= config.score_good_max:
            return ContextScoreLabel.GOOD
        return ContextScoreLabel.EXCELLENT
