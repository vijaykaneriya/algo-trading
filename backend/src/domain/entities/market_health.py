"""
domain/entities/market_health.py

MarketHealth — MarketHealthAnalyzer's output: a bundle of independent
diagnostic signals about the CURRENT candle relative to recent history,
distinct from trend/volatility/momentum (which describe direction and
magnitude of movement, not the market's internal "quality").

market_breadth is explicitly reserved, always None today: real breadth
(advancers vs decliners) needs data from many instruments simultaneously,
which this engine — deliberately scoped to one underlying (see
ContextConfiguration) — has no input for. Declaring the field now,
always unset, is what the spec's "Future support: Market Breadth" means
in practice: the shape is ready, nothing fakes a value in the meantime.
"""

from dataclasses import dataclass
from enum import Enum


class GapDirection(str, Enum):
    NONE = "NONE"
    UP = "UP"
    DOWN = "DOWN"


class RangeState(str, Enum):
    CONTRACTION = "CONTRACTION"
    NORMAL = "NORMAL"
    EXPANSION = "EXPANSION"


class VolumeParticipation(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


@dataclass(frozen=True, slots=True)
class MarketHealth:
    gap_percent: float
    gap_direction: GapDirection
    range_state: RangeState
    volume_participation: VolumeParticipation
    price_stable: bool
    trend_continuation: bool
    market_breadth: float | None = None  # reserved for future multi-instrument breadth support
