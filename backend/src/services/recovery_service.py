"""
services/recovery_service.py

RecoveryService — startup recovery, honestly scoped around what's
actually achievable without modifying TradeManagementEngine, PaperBroker,
or DhanBroker (all off-limits this step).

What genuinely recovers:
  - Every persisted table (wallet snapshots, orders, trades, positions,
    signals, strategies) survives a process restart by construction —
    it's in PostgreSQL, not memory.
  - DhanBroker's real positions live on Dhan's own servers. Step 13's
    TradeManagementEngine.reconcile() (unmodified — already handles
    exactly this) re-adopts them into a fresh in-memory ManagedTrade the
    moment it's called; this service's only job is to call it at startup.
  - Every PAPER_TRADING/LIVE_TRADING builder-authored strategy re-
    registers into the Live Strategy Runtime (StrategyRegistryService.
    recover_deployed_strategies(), Live Strategy Runtime step) — but
    candle history begins cold every time, identical to a fresh deploy;
    see that method's own docstring for why no backfill is possible.

What does NOT genuinely recover:
  - PaperBroker's own in-memory positions/orders/wallet are gone the
    instant the process exits, and there is no method on PaperBroker
    this service is allowed to call to re-inject persisted state into it
    (that would require modifying PaperBroker, which is off-limits).
    This service reports what the database last knew, for an operator to
    review, and otherwise starts a fresh paper account — the same honest
    limitation most paper-trading sandboxes have.
"""

from loguru import logger

from src.services.persistence_service import PersistenceService
from src.services.strategy_registry_service import StrategyRegistryService
from src.services.trade_management_engine import TradeManagementEngine


class RecoveryService:
    def __init__(
        self,
        engine: TradeManagementEngine,
        persistence: PersistenceService,
        mode: str,
        *,
        strategy_registry: StrategyRegistryService | None = None,
    ) -> None:
        self._engine = engine
        self._persistence = persistence
        self._mode = mode
        self._strategy_registry = strategy_registry

    async def recover(self) -> dict:
        """Called once at startup (see api/dependencies/database.py). Returns a summary for logging/inspection."""
        last_wallet = await self._persistence.get_latest_wallet_snapshot(self._mode)

        reconcile_summary = await self._engine.reconcile()

        strategy_recovery = (
            await self._strategy_registry.recover_deployed_strategies() if self._strategy_registry is not None else {"registered": 0, "skipped": 0}
        )

        summary = {
            "mode": self._mode,
            "last_known_wallet_net_worth": last_wallet.net_worth if last_wallet else None,
            "last_known_wallet_snapshot_at": last_wallet.snapshot_at.isoformat() if last_wallet else None,
            "adopted_positions": reconcile_summary.adopted,
            "closed_externally": reconcile_summary.closed_externally,
            "strategies_registered": strategy_recovery["registered"],
            "strategies_skipped": strategy_recovery["skipped"],
            "note": (
                "PaperBroker state is NOT restored (in-memory only, by design of the "
                "unmodifiable broker layer) — 'adopted_positions' reflects only real "
                "positions found live on the broker (meaningful for DhanBroker). "
                "Recovered strategies begin with cold candle history — no backfill "
                "mechanism exists anywhere in this codebase."
            ),
        }
        logger.info(f"RecoveryService: startup recovery complete | {summary}")
        return summary
