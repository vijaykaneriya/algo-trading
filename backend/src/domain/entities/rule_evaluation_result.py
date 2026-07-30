"""
domain/entities/rule_evaluation_result.py

Result types for evaluating one rule block / one rule section (Entry or
Confirmation) of a `builder_definition` against a RuleEvaluationContext.

`bias` exists because, unlike EmaRsiVwapEvaluator's single hardcoded
bullish+bearish pair, a composed AND/OR set of blocks must agree on
*direction* before a signal is legitimate — two blocks that both "pass"
but imply opposite trades is a conflict, not a signal. `NEUTRAL` is a
third state, distinct from a conflict: a block like VOLUME_BREAKOUT
confirms strength without asserting a direction of its own, and should
never itself cause (or block) a directional agreement among the other
blocks in its section.
"""

from dataclasses import dataclass, field
from typing import Literal

Bias = Literal["BULLISH", "BEARISH", "NEUTRAL"]


@dataclass(frozen=True, slots=True)
class BlockResult:
    """One rule block's outcome. `bias` is None only when `block_type` isn't supported by the interpreter."""

    block_id: str
    block_type: str
    passed: bool
    bias: Bias | None
    reason: str


@dataclass(frozen=True, slots=True)
class SectionResult:
    """
    A section's outcome (its AND/OR combinator already applied).

    `bias` is `None` whenever `passed` is False, and also whenever
    `passed` is True but every passing block was NEUTRAL — there's
    nothing to trade on without a directional block agreeing.
    """

    passed: bool
    bias: Literal["BULLISH", "BEARISH"] | None
    block_results: list[BlockResult] = field(default_factory=list)
