"""
api/dependencies/signal_engine.py

FastAPI dependency provider for SignalEngine.

Unlike HistoricalDataService/IndicatorService (cheap, stateless, built
fresh per request), SignalEngine carries meaningful state — its registered
evaluators and its "last candle evaluated per (symbol, timeframe,
strategy)" tracking for duplicate-signal suppression. Rebuilding it per
request would make that tracking meaningless: every request would look
like the first one ever made. A module-level singleton, built once at
import time, is what makes "no duplicate signals for the same candle"
actually mean something across repeated calls to the endpoint.

Paper Trading Readiness addition: a second on_signal() subscriber
(SignalEngine.on_signal() already supports multiple — DecisionMonitor is
the other one) persists every live-generated, non-HOLD signal via the
already-implemented PersistenceService.record_signal() — previously only
reachable from the manual POST /signal/evaluate route. Same sync-callback
-> asyncio.create_task(...) -> async persistence bridge api/dependencies/
trade.py's _on_trade_event already established; the lazy import inside
the callback avoids any import-order fragility between this module and
database.py, same reasoning trade.py's own lazy imports already use.
"""

import asyncio
from typing import Annotated

from fastapi import Depends
from loguru import logger

from src.domain.entities.signal import StrategyResult
from src.services.signal_engine import SignalEngine
from src.services.signal_evaluators.ema_rsi_vwap_evaluator import EmaRsiVwapEvaluator

_signal_engine = SignalEngine()
_signal_engine.register(EmaRsiVwapEvaluator())


async def _persist_signal(result: StrategyResult) -> None:
    from src.api.dependencies.database import get_persistence_service

    try:
        await get_persistence_service().record_signal(result)
    except Exception as exc:
        logger.error(f"SignalEngine persistence hook failed for {result.strategy_name}/{result.signal.symbol}: {exc}")


def _on_signal_generated(result: StrategyResult) -> None:
    asyncio.create_task(_persist_signal(result))


_signal_engine.on_signal(_on_signal_generated)


def get_signal_engine() -> SignalEngine:
    return _signal_engine


SignalEngineDep = Annotated[SignalEngine, Depends(get_signal_engine)]
