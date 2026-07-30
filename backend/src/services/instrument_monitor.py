"""
services/instrument_monitor.py

InstrumentMonitor — the background service. Pure scheduling, same split
as TradeMonitor/TradeManagementEngine (Step 13): this class owns the
asyncio task and the two-speed cadence; InstrumentSelectionEngine owns
every actual decision.

Two-speed loop, matching the spec:
  - Every spot_refresh_interval_seconds (default 5s): check_spot() — cheap,
    cache-backed in the common case.
  - Every watchlist_refresh_interval_seconds (default 30s), OR immediately
    if check_spot() reports an ATM/expiry change: refresh() — the full
    rebuild-diff-subscribe-publish pipeline.
"""

import asyncio

from loguru import logger

from src.services.instrument_selection_engine import InstrumentSelectionEngine


class InstrumentMonitor:
    def __init__(
        self, engine: InstrumentSelectionEngine, spot_interval_seconds: float, watchlist_interval_seconds: float
    ) -> None:
        self._engine = engine
        self._spot_interval = spot_interval_seconds
        self._watchlist_interval = watchlist_interval_seconds
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("InstrumentMonitor: already running")
            return
        try:
            await self._engine.refresh(reason="initial")
        except Exception as exc:
            # Don't let a transient failure (e.g. a Dhan API timeout) abort
            # startup — the loop below retries refresh() every spot_interval
            # until it succeeds, so start anyway rather than leaving the
            # monitor permanently dead with no retry path.
            logger.error(f"InstrumentMonitor: initial refresh failed, will retry in loop: {exc}")
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="instrument_monitor")
        logger.info(
            f"InstrumentMonitor: started | spot_interval={self._spot_interval}s "
            f"watchlist_interval={self._watchlist_interval}s"
        )

    async def stop(self) -> None:
        if not self._running:
            logger.info("InstrumentMonitor: already stopped")
            return
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("InstrumentMonitor: stopped")

    async def _run_loop(self) -> None:
        elapsed_since_full_refresh = 0.0
        while self._running:
            try:
                needs_immediate_refresh = await self._engine.check_spot()
                if needs_immediate_refresh:
                    await self._engine.refresh(reason="atm_or_expiry_change")
                    elapsed_since_full_refresh = 0.0
                elif elapsed_since_full_refresh >= self._watchlist_interval:
                    await self._engine.refresh(reason="scheduled")
                    elapsed_since_full_refresh = 0.0
            except Exception as exc:
                logger.error(f"InstrumentMonitor: refresh cycle failed: {exc}")

            await asyncio.sleep(self._spot_interval)
            elapsed_since_full_refresh += self._spot_interval
