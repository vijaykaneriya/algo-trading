"""
services/context_monitor.py

ContextMonitor — pure scheduling, same Monitor/Engine split as
InstrumentMonitor/ScannerMonitor: this class owns the asyncio task and
the single context_interval_seconds cadence; MarketContextEngine owns
every actual analysis decision.
"""

import asyncio

from loguru import logger

from src.services.market_context_engine import MarketContextEngine


class ContextMonitor:
    def __init__(self, engine: MarketContextEngine, interval_seconds: float) -> None:
        self._engine = engine
        self._interval = interval_seconds
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("ContextMonitor: already running")
            return
        await self._engine.refresh(reason="initial")
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="context_monitor")
        logger.info(f"ContextMonitor: started | interval={self._interval}s")

    async def stop(self) -> None:
        if not self._running:
            logger.info("ContextMonitor: already stopped")
            return
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("ContextMonitor: stopped")

    async def _run_loop(self) -> None:
        while self._running:
            await asyncio.sleep(self._interval)
            try:
                await self._engine.refresh(reason="scheduled")
            except Exception as exc:
                logger.error(f"ContextMonitor: refresh cycle failed: {exc}")
