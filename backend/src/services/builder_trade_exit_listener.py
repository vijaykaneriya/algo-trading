"""
services/builder_trade_exit_listener.py

Bridges TradeManagementEngine's on_event(TRADE_OPENED) hook to
builder_exit_mapper.py — when a trade opens for a builder-authored
strategy, applies whatever FIXED_TARGET/MULTIPLE_TARGETS/TRAILING_STOP
exit rules its definition has configured.

NOT subscribed anywhere in this step. A trade can only ever open for a
builder-authored strategy once the separate, deliberately deferred
live-wiring bridge exists (StrategyManager has no live candle feed
today — see this step's plan) — subscribing this now would be dead code
in production. Built and unit-tested standalone so it's ready to wire in
(a one-line `trade_engine.on_event(listener)` call) once that bridge
lands.

`__call__` matches TradeManagementEngine.on_event()'s synchronous
callback shape, but the real work (looking up the strategy, calling
register_target_strategy()/set_trailing_stop_percent()) is genuinely
async and lock-acquiring — a sync callback can't await those directly, so
it schedules apply_exit_rules() as a background task. Tests exercise
apply_exit_rules() directly (awaited), not __call__, to stay
deterministic rather than depending on a scheduled task's timing.
"""

import asyncio

from loguru import logger

from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.services.builder_exit_mapper import build_target_strategy, resolve_trailing_percent
from src.services.strategy_registry_service import StrategyRegistryService
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine

_TARGET_BLOCK_TYPES = {"FIXED_TARGET", "MULTIPLE_TARGETS"}


class BuilderTradeExitListener:
    def __init__(self, trade_engine: TradeManagementEngine, registry: StrategyRegistryService, default_config: TradeManagementConfig) -> None:
        self._trade_engine = trade_engine
        self._registry = registry
        self._default_config = default_config

    def __call__(self, event: TradeEvent) -> None:
        if event.event_type is not TradeEventType.TRADE_OPENED:
            return
        asyncio.create_task(self.apply_exit_rules(event))

    async def apply_exit_rules(self, event: TradeEvent) -> None:
        trade_id = event.payload.get("trade_id", "")
        trade = self._trade_engine.get_trade(trade_id)
        if trade is None:
            return

        strategy = await self._registry.get_strategy(trade.strategy_name)
        if strategy is None or strategy.builder_definition is None:
            return  # not a builder-authored strategy — nothing for this listener to do

        exit_blocks = (strategy.builder_definition.get("exit_rules") or {}).get("blocks", [])
        for block in exit_blocks:
            if not block.get("enabled", True):
                continue
            block_type = block.get("type")

            if block_type in _TARGET_BLOCK_TYPES:
                target_strategy = build_target_strategy(block, self._default_config)
                if target_strategy is not None:
                    try:
                        await self._trade_engine.register_target_strategy(trade.symbol, target_strategy)
                    except ValueError as exc:
                        logger.warning(f"BuilderTradeExitListener: could not register target strategy | symbol={trade.symbol} error={exc}")

            elif block_type == "TRAILING_STOP":
                percent = resolve_trailing_percent(block)
                if percent is not None:
                    try:
                        await self._trade_engine.set_trailing_stop_percent(trade.symbol, percent)
                    except ValueError as exc:
                        logger.warning(f"BuilderTradeExitListener: could not set trailing stop | symbol={trade.symbol} error={exc}")
