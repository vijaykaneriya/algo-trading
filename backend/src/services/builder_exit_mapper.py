"""
services/builder_exit_mapper.py

Maps a builder_definition's exit-rule blocks onto the existing Trade
Management Engine's real exit mechanisms — FIXED_TARGET/MULTIPLE_TARGETS
via the existing TargetStrategy classes, TRAILING_STOP via a direct
ManagedTrade.trailing_stop_percent set (see
TradeManagementEngine.set_trailing_stop_percent()). The other 5 exit
types in the frontend's rule catalog (TIME_EXIT, BREAK_EVEN, EMA_EXIT,
ATR_EXIT, CUSTOM_EXIT) don't fit the current per-trade data model without
real engine/entity changes: TIME_EXIT/BREAK_EVEN are engine-global
config today (TradeManagementConfig), not per-trade; EMA_EXIT/ATR_EXIT
need live candle history, which StopLossStrategy.calculate(trade) has no
way to receive. Recognized and reported honestly via
exit_rule_support_status() — never silently ignored, never treated as
enforced.

Pure — no engine calls, no I/O. The caller (BuilderTradeExitListener) is
responsible for actually calling TradeManagementEngine with whatever this
module returns.
"""

from dataclasses import replace

from src.domain.interfaces.target_strategy import TargetStrategy
from src.services.target_strategies import MultipleTargetStrategy, PercentageTargetStrategy
from src.services.trade_management_config import TradeManagementConfig

_SUPPORTED_EXIT_TYPES = {"FIXED_TARGET", "MULTIPLE_TARGETS", "TRAILING_STOP"}
_KNOWN_EXIT_TYPES = _SUPPORTED_EXIT_TYPES | {"TIME_EXIT", "BREAK_EVEN", "EMA_EXIT", "ATR_EXIT", "CUSTOM_EXIT"}


def exit_rule_support_status(block_type: str) -> str:
    """'supported' | 'not yet enforced' | 'unsupported' — for surfacing exit-rule status honestly wherever needed."""
    if block_type in _SUPPORTED_EXIT_TYPES:
        return "supported"
    if block_type in _KNOWN_EXIT_TYPES:
        return "not yet enforced"
    return "unsupported"


def build_target_strategy(exit_block: dict, config: TradeManagementConfig) -> TargetStrategy | None:
    """FIXED_TARGET -> PercentageTargetStrategy, MULTIPLE_TARGETS -> MultipleTargetStrategy. None for any other type."""
    block_type = exit_block.get("type")
    params = exit_block.get("params") or {}

    if block_type == "FIXED_TARGET":
        percent = float(params.get("percent", 2))
        return PercentageTargetStrategy(config, percent)

    if block_type == "MULTIPLE_TARGETS":
        raw = str(params.get("targets", "1,2,3"))
        percents = tuple(float(p.strip()) for p in raw.split(",") if p.strip())
        if not percents:
            return None
        # multi_target_exit_percents (how much qty to book per rung) has no
        # builder-authored equivalent — the block only lets an author set
        # price levels, so this keeps the engine's own configured/default
        # per-rung booking split rather than inventing one.
        return MultipleTargetStrategy(replace(config, multi_target_percents=percents))

    return None


def resolve_trailing_percent(exit_block: dict) -> float | None:
    """TRAILING_STOP -> the trailPercent param. None for any other type."""
    if exit_block.get("type") != "TRAILING_STOP":
        return None
    params = exit_block.get("params") or {}
    return float(params.get("trailPercent", 1))
