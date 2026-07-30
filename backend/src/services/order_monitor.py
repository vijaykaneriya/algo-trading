"""
services/order_monitor.py

OrderMonitor — pure scheduling, same Monitor/Engine split as
InstrumentMonitor/ScannerMonitor/ContextMonitor/TradeMonitor: this class
owns the asyncio task and the polling cadence; OrderExecutionEngine owns
every actual execution decision. Polls every still-open (non-terminal)
tracked execution via OrderExecutionEngine.refresh() — detecting fills,
partial fills, rejection, and cancellation the broker itself reports —
and marks anything that has sat open longer than execution_timeout_seconds
as TIMEOUT.

NOT started automatically anywhere — same deliberate scoping as every
other Monitor in this codebase ("orchestration will be implemented in a
later step," per this step's own spec). Constructed and available via DI
for whenever that orchestration decision is made.
"""

import asyncio
from datetime import datetime, timezone

from loguru import logger

from src.services.execution_configuration import ExecutionConfiguration
from src.services.order_execution_engine import OrderExecutionEngine


class OrderMonitor:
    def __init__(self, engine: OrderExecutionEngine, config: ExecutionConfiguration) -> None:
        self._engine = engine
        self._config = config
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("OrderMonitor: already running")
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="order_monitor")
        logger.info(
            f"OrderMonitor: started | polling_interval={self._config.polling_interval_seconds}s "
            f"execution_timeout={self._config.execution_timeout_seconds}s"
        )

    async def stop(self) -> None:
        if not self._running:
            logger.info("OrderMonitor: already stopped")
            return
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("OrderMonitor: stopped")

    async def _run_loop(self) -> None:
        while self._running:
            await asyncio.sleep(self._config.polling_interval_seconds)
            try:
                await self._poll_once()
            except Exception as exc:
                logger.error(f"OrderMonitor: poll cycle failed: {exc}")

    async def _poll_once(self) -> None:
        now = datetime.now(timezone.utc)
        for result in self._engine.get_all_orders():
            if result.is_terminal:
                continue
            if result.submitted_at is not None:
                age_seconds = (now - result.submitted_at).total_seconds()
                if age_seconds > self._config.execution_timeout_seconds:
                    self._engine.mark_timeout(result.trade_id)
                    continue
            await self._engine.refresh(result.trade_id)
