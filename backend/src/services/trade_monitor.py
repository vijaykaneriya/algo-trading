"""
services/trade_monitor.py

TradeMonitor — the background service. Pure scheduling: it owns the
asyncio task and the poll/sync cadence, and delegates every actual
decision to TradeManagementEngine (Single Responsibility — this class
has no trade logic of its own, just a loop and a reconcile cadence).

Still deliberately NOT auto-started anywhere (matches Step 13's explicit
"The monitor must NOT start automatically. The Trading Orchestrator will
control its lifecycle in the next step" and every other Monitor class in
this codebase) — nothing about this enhancement changes that.

Step 13 enhancement additions:
  - on_trades_changed: an optional async callback invoked with the list
    of ManagedTrade objects that changed state on a given tick. This is
    the "Persist Trade Updates" hook — kept as constructor-injected
    dependency, not a hardcoded PersistenceService import, so this class
    stays testable without a database and consistent with how every
    other engine/monitor in this codebase avoids depending on
    infrastructure directly. None (the default) preserves the exact
    prior behavior of never persisting anything from the background
    loop.
  - archive_interval_seconds: a periodic call to
    engine.archive_completed_trades(), on its own cadence independent of
    poll/sync (keeping the hot _trades dict bounded over a long-running
    process). 0 (the default) disables it — matches "additive, opt-in".
"""

import asyncio
from collections.abc import Awaitable, Callable

from loguru import logger

from src.domain.entities.managed_trade import ManagedTrade
from src.services.trade_management_engine import TradeManagementEngine

TradesChangedCallback = Callable[[list[ManagedTrade]], Awaitable[None]]


class TradeMonitor:
    """Runs TradeManagementEngine.monitor_tick() on a fixed interval, with periodic broker reconciliation."""

    def __init__(
        self,
        engine: TradeManagementEngine,
        poll_interval_seconds: float,
        sync_interval_seconds: float,
        on_trades_changed: TradesChangedCallback | None = None,
        archive_interval_seconds: float = 0.0,
    ) -> None:
        self._engine = engine
        self._poll_interval = poll_interval_seconds
        self._sync_interval = sync_interval_seconds
        self._on_trades_changed = on_trades_changed
        self._archive_interval = archive_interval_seconds
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("TradeMonitor: already running")
            return
        await self._engine.reconcile()  # recovery: adopt whatever the broker already has open
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="trade_monitor")
        logger.info(
            f"TradeMonitor: started | poll_interval={self._poll_interval}s sync_interval={self._sync_interval}s "
            f"archive_interval={self._archive_interval}s persistence_hook={'on' if self._on_trades_changed else 'off'}"
        )

    async def stop(self) -> None:
        if not self._running:
            logger.info("TradeMonitor: already stopped")
            return
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("TradeMonitor: stopped")

    async def _run_loop(self) -> None:
        elapsed_since_sync = 0.0
        elapsed_since_archive = 0.0
        while self._running:
            try:
                changed = await self._engine.monitor_tick()
                if changed:
                    logger.info(f"TradeMonitor: tick applied {len(changed)} state change(s)")
                    if self._on_trades_changed is not None:
                        try:
                            await self._on_trades_changed(changed)
                        except Exception as exc:
                            logger.error(f"TradeMonitor: on_trades_changed persistence hook failed: {exc}")
            except Exception as exc:
                logger.error(f"TradeMonitor: monitor_tick failed: {exc}")

            if elapsed_since_sync >= self._sync_interval:
                try:
                    await self._engine.reconcile()
                except Exception as exc:
                    logger.error(f"TradeMonitor: reconcile failed: {exc}")
                elapsed_since_sync = 0.0

            if self._archive_interval > 0 and elapsed_since_archive >= self._archive_interval:
                try:
                    self._engine.archive_completed_trades()
                except Exception as exc:
                    logger.error(f"TradeMonitor: archive_completed_trades failed: {exc}")
                elapsed_since_archive = 0.0

            await asyncio.sleep(self._poll_interval)
            elapsed_since_sync += self._poll_interval
            elapsed_since_archive += self._poll_interval
