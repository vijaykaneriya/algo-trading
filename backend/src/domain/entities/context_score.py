"""
domain/entities/context_score.py

ContextScore — the normalized 0-100 output of ContextScorer, plus the
band label the spec's example maps it to (0-30 Poor / 31-60 Average /
61-80 Good / 81-100 Excellent — band boundaries are configuration, see
ContextConfiguration, never hardcoded here) and a breakdown so a caller
can see which factor drove the number, without needing to reach into
ContextScorer's internals.

ContextStatus is the coarser, three-state read a strategy actually
gates on ("is this worth evaluating at all") — see
domain/entities/context_snapshot.py for where it's used. Kept as a
separate concept from ContextScoreLabel: a strategy cares about
FAVORABLE/NEUTRAL/UNFAVORABLE; a human dashboard cares about the finer
Poor/Average/Good/Excellent label. Both derive from the same score via
independently configurable thresholds.
"""

from dataclasses import dataclass, field
from enum import Enum


class ContextScoreLabel(str, Enum):
    POOR = "POOR"
    AVERAGE = "AVERAGE"
    GOOD = "GOOD"
    EXCELLENT = "EXCELLENT"


class ContextStatus(str, Enum):
    UNFAVORABLE = "UNFAVORABLE"
    NEUTRAL = "NEUTRAL"
    FAVORABLE = "FAVORABLE"


@dataclass(frozen=True, slots=True)
class ContextScore:
    value: float  # 0-100
    label: ContextScoreLabel
    breakdown: dict[str, float] = field(default_factory=dict)
