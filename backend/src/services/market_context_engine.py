"""
services/market_context_engine.py

MarketContextEngine — the top-level orchestrator: fetches recent candles
(MarketContextDataProvider), runs ContextAnalyzer, diffs against the
previous snapshot (ContextPublisher), stores the result (ContextCache),
and emits events. No separate MarketContextProvider ABC/implementation
split — the spec's Architecture list names only "MarketContextEngine"
for this role, the same precedent InstrumentSelectionEngine set in Step
10.5 (one concrete orchestrator class, no ABC, because the spec named
only one class). MarketContextEngine still structurally satisfies the
MarketContextProvider Protocol (domain/interfaces/market_context_provider.py)
for a future Strategy Engine, without declaring any inheritance.

This class does ONLY context analysis — nothing here imports
SignalEngine, RiskManager, TradingEngine, the Market Scanner, or any
broker, and nothing here decides whether to enter a trade. It describes
the environment; it never acts on it.
"""

from collections.abc import Callable
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.context_event import ContextEvent
from src.domain.entities.context_snapshot import ContextSnapshot
from src.services.context_analyzer import ContextAnalyzer
from src.services.context_cache import ContextCache
from src.services.context_configuration import ContextConfiguration
from src.services.context_publisher import ContextPublisher
from src.services.market_context_data_provider import MarketContextDataProvider

ContextEventCallback = Callable[[ContextEvent], None]


class MarketContextEngine:
    def __init__(
        self,
        data_provider: MarketContextDataProvider,
        context_analyzer: ContextAnalyzer,
        cache: ContextCache,
        publisher: ContextPublisher,
        config: ContextConfiguration,
    ) -> None:
        self._data_provider = data_provider
        self._context_analyzer = context_analyzer
        self._cache = cache
        self._publisher = publisher
        self._config = config
        self._event_callbacks: list[ContextEventCallback] = []

    def on_event(self, callback: ContextEventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_current(self) -> ContextSnapshot | None:
        return self._cache.get_current()

    def get_history(self, limit: int | None = None) -> list[ContextSnapshot]:
        return self._cache.get_history(limit)

    async def refresh(self, reason: str = "scheduled") -> ContextSnapshot:
        await self._data_provider.start()  # idempotent — connects on first real use
        candles = await self._data_provider.get_recent_candles(self._config)
        now = datetime.now(timezone.utc)

        snapshot = self._context_analyzer.analyze(candles, now, self._config)
        previous = self._cache.get_current()
        events = self._publisher.diff_and_build_events(snapshot, previous)

        self._cache.set_current(snapshot)
        for event in events:
            self._emit(event)

        logger.info(
            f"MarketContextEngine: refreshed | reason={reason} session={snapshot.session.value} "
            f"trend={snapshot.trend.value} volatility={snapshot.volatility.value} "
            f"score={snapshot.score.value} status={snapshot.status.value} events={len(events)}"
        )
        return snapshot

    def _emit(self, event: ContextEvent) -> None:
        logger.debug(f"MarketContextEngine: event {event.event_type.value} | {event.payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"MarketContextEngine: on_event callback error: {exc}")
