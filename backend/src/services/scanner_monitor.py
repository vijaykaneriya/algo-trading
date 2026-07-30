"""
services/scanner_monitor.py

ScannerMonitor — pure scheduling, same Monitor/Engine split as
InstrumentMonitor/InstrumentSelectionEngine (Step 10.5) and
TradeMonitor/TradeManagementEngine (Step 13): this class owns the
asyncio task and the single scanner_interval_seconds cadence (the spec
lists one "Scanner Interval" setting, unlike Instrument Selection's
two-speed spot/watchlist cadence); ScannerEngine owns every actual
filtering/scoring decision.
"""

import asyncio

from loguru import logger

from src.domain.interfaces.market_scanner import MarketScanner


class ScannerMonitor:
    def __init__(self, engine: MarketScanner, interval_seconds: float) -> None:
        self._engine = engine
        self._interval = interval_seconds
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("ScannerMonitor: already running")
            return
        try:
            await self._engine.run(reason="initial")
        except Exception as exc:
            # Same reasoning as InstrumentMonitor.start(): don't let a
            # transient failure abort startup and leave the loop (and its
            # retries) never running at all.
            logger.error(f"ScannerMonitor: initial run failed, will retry in loop: {exc}")
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="scanner_monitor")
        logger.info(f"ScannerMonitor: started | interval={self._interval}s")

    async def stop(self) -> None:
        if not self._running:
            logger.info("ScannerMonitor: already stopped")
            return
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("ScannerMonitor: stopped")

    async def _run_loop(self) -> None:
        while self._running:
            await asyncio.sleep(self._interval)
            try:
                await self._engine.run(reason="scheduled")
            except Exception as exc:
                logger.error(f"ScannerMonitor: scan cycle failed: {exc}")
