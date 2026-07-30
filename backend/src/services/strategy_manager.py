"""
services/strategy_manager.py

StrategyManager — registers, removes, and executes strategies without
knowing anything about their internals.

Why this design?
  - Dependency Inversion: the manager depends only on the `Strategy`
    abstraction (domain/interfaces/strategy.py), never on a concrete
    strategy class. It can run DemoStrategy today and EMA/RSI/MACD/VWAP/
    SuperTrend/Breakout strategies later without a single line here changing.
  - Open/Closed: new strategies extend the system by adding a new class
    and calling register() — StrategyManager itself never needs modification.
  - Single Responsibility: this class only manages the strategy lifecycle
    and fans a candle out to all of them. It has no indicator math, no
    order logic, no persistence.

What this does NOT do:
  - No order placement, no trading
  - No persistence
  - No Dhan API calls
"""

from loguru import logger

from src.domain.entities.candle import Candle
from src.domain.entities.signal import StrategyResult
from src.domain.interfaces.strategy import Strategy


class StrategyManager:
    """Owns the set of active strategies and runs them uniformly."""

    def __init__(self) -> None:
        self._strategies: dict[str, Strategy] = {}

    def register(self, strategy: Strategy) -> None:
        """
        Register a strategy instance and initialize it.

        Raises ValueError if a strategy with the same name is already
        registered — names must be unique so results can be attributed
        unambiguously.
        """
        if strategy.name in self._strategies:
            raise ValueError(f"Strategy '{strategy.name}' is already registered")

        strategy.initialize()
        self._strategies[strategy.name] = strategy
        logger.info(f"StrategyManager: registered strategy '{strategy.name}'")

    def remove(self, name: str) -> None:
        """Remove a registered strategy by name. No-op if it isn't registered."""
        if self._strategies.pop(name, None) is not None:
            logger.info(f"StrategyManager: removed strategy '{name}'")

    def reset(self, name: str | None = None) -> None:
        """Reset one strategy's internal state, or all strategies if name is None."""
        if name is not None:
            if name not in self._strategies:
                raise ValueError(f"Strategy '{name}' is not registered")
            targets = [self._strategies[name]]
        else:
            targets = list(self._strategies.values())

        for strategy in targets:
            strategy.reset()
            logger.debug(f"StrategyManager: reset strategy '{strategy.name}'")

    def list_strategies(self) -> list[str]:
        """Return the names of all currently registered strategies."""
        return list(self._strategies.keys())

    def on_new_candle(self, candle: Candle) -> list[StrategyResult]:
        """
        Run every registered strategy against one new candle.

        A strategy that raises is logged and skipped — one broken strategy
        must never prevent the others from producing signals.
        """
        results: list[StrategyResult] = []
        for strategy in self._strategies.values():
            try:
                signal = strategy.on_new_candle(candle)
            except Exception as exc:
                logger.error(f"StrategyManager: strategy '{strategy.name}' raised: {exc}")
                continue
            results.append(StrategyResult(strategy_name=strategy.name, signal=signal))
        return results
