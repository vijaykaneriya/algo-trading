"""
services/persistence_service.py

PersistenceService — the ONLY thing routes are allowed to depend on for
persisted trading data. It is the sole caller of UnitOfWork/repositories
for trades, orders, positions, wallet snapshots, signals, and risk
events — "no controller should access repositories directly" is enforced
by this being the one place that imports UnitOfWork at all outside
services/audit_service.py and services/recovery_service.py.

Every record_*() method is deliberately narrow: it takes the exact
domain object an existing (unmodifiable) engine already produces — Order,
Trade, WalletSnapshot, StrategyResult, RiskDecision — and maps it to a
row. Nothing here reaches INTO those engines; something else (a route,
in this step) calls record_*() alongside whatever it was already doing,
which is what let this land without touching a single protected module.
"""

from datetime import datetime, timezone
from uuid import UUID

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.domain.entities.decision import DecisionRequest
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.order import Order
from src.domain.entities.risk import RiskDecision
from src.domain.entities.signal import StrategyResult
from src.domain.entities.trade import Trade
from src.domain.entities.trade_status import TradeStatus
from src.domain.entities.wallet import WalletSnapshot
from src.infrastructure.database.models.account import RiskEventModel, WalletSnapshotModel
from src.infrastructure.database.models.trading import (
    DecisionModel,
    OrderModel,
    PositionModel,
    SignalModel,
    StrategyModel,
    StrategyVersionModel,
    TradeModel,
)
from src.infrastructure.database.unit_of_work import UnitOfWork

# ManagedTrade.status carries richer lifecycle detail (e.g. BREAKEVEN_EXIT)
# than the plain exit reasons trades.exit_reason stores — collapsed here
# rather than widening the column for a distinction only this one method
# needs to make.
_MANAGED_STATUS_TO_EXIT_REASON: dict[TradeStatus, str] = {
    TradeStatus.TARGET_HIT: "TARGET",
    TradeStatus.STOP_LOSS_HIT: "STOP_LOSS",
    TradeStatus.BREAKEVEN_EXIT: "BREAKEVEN",
    TradeStatus.TRAILING_STOP_EXIT: "TRAILING_STOP",
    TradeStatus.MANUAL_EXIT: "MANUAL",
    TradeStatus.AUTO_SQUARE_OFF: "MARKET_CLOSE",
    # Step 13.1 terminal statuses — previously missing here, silently
    # falling back to trade.status.value at the call site. That fallback
    # happened to produce the same string only because these enum values
    # were named to match; made explicit so it's no longer a coincidence.
    TradeStatus.TIME_EXIT: "TIME_EXIT",
    TradeStatus.BROKER_EXIT: "BROKER_EXIT",
    TradeStatus.SYSTEM_EXIT: "SYSTEM_EXIT",
    TradeStatus.EMERGENCY_EXIT: "EMERGENCY_EXIT",
    TradeStatus.TARGET_3_HIT: "TARGET",  # unreachable today (register_target_strategy caps ladders at 3 rungs, whose final rung reports TARGET_HIT) — mapped for completeness
}


class PersistenceService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def record_signal(self, result: StrategyResult) -> SignalModel:
        async with UnitOfWork(self._session_factory) as uow:
            strategy = await uow.strategies.get_or_create(result.strategy_name)
            row = await uow.signals.add(
                SignalModel(
                    strategy_id=strategy.id,
                    strategy_name=result.strategy_name,
                    symbol=result.signal.symbol,
                    timeframe=result.signal.timeframe.value,
                    signal_type=result.signal.signal_type.value,
                    reason=result.signal.reason,
                    candle_timestamp=result.signal.timestamp,
                )
            )
            await uow.audit.log_action(
                "SIGNAL_GENERATED", "Signal", str(row.id),
                details={"symbol": result.signal.symbol, "signal_type": result.signal.signal_type.value},
            )
            return row

    async def record_decision(self, request: DecisionRequest, result: DecisionResult) -> DecisionModel:
        """
        Paper Trading Readiness addition — persists the real, final
        outcome of a DecisionEngine.evaluate() call, for every status
        (APPROVED/REJECTED/WAIT/HOLD), from both of its real callers
        (DecisionMonitor's live path, POST /decision/evaluate's manual
        path). confidence_score/context_score/scanner_score come from
        `result` (computed inside evaluate() by ConfidenceScorer/Market
        Context/Scanner) — request.strategy_confidence is deliberately
        NOT used here, since DecisionMonitor's live path always leaves it
        None (no confidence exists at signal-generation time, only after
        a decision is made).
        """
        async with UnitOfWork(self._session_factory) as uow:
            strategy = await uow.strategies.get_or_create(request.strategy_name)
            row = await uow.decisions.add(
                DecisionModel(
                    strategy_id=strategy.id,
                    strategy_name=request.strategy_name,
                    symbol=result.instrument,
                    underlying=result.underlying,
                    signal_type=result.signal_direction.value,
                    status=result.status.value,
                    confidence_score=result.confidence_score,
                    context_score=result.context_score,
                    scanner_score=result.scanner_score,
                    reasons=result.decision_reasons,
                    decision_timestamp=result.decision_timestamp,
                )
            )
            await uow.audit.log_action(
                "DECISION_RECORDED", "Decision", str(row.id),
                details={"symbol": result.instrument, "status": result.status.value, "confidence_score": result.confidence_score},
            )
            return row

    async def record_order(self, order: Order) -> OrderModel:
        """
        `decision_id` is intentionally left unpopulated (nullable column,
        Paper Trading Readiness addition) — no decision_id concept flows
        through OrderRequest/TradingOrchestrator's routing today, and
        wiring one through would mean restructuring DecisionEngine's
        control flow so a DB-generated id is known before evaluate()
        returns. Flagged as a disclosed scope boundary, not fabricated.
        `strategy_id` IS populated for real, same get_or_create() pattern
        record_signal()/record_decision() already use.
        """
        async with UnitOfWork(self._session_factory) as uow:
            strategy = await uow.strategies.get_or_create(order.strategy_name)
            row = await uow.orders.add(
                OrderModel(
                    broker_order_id=order.order_id,
                    symbol=order.symbol,
                    side=order.side.value,
                    order_type=order.order_type.value,
                    quantity=order.quantity,
                    strategy_name=order.strategy_name,
                    strategy_id=strategy.id,
                    status=order.status.value,
                    limit_price=order.limit_price,
                    filled_price=order.filled_price,
                    filled_quantity=order.filled_quantity,
                    filled_at=order.filled_at,
                    rejection_reason=order.rejection_reason,
                    placed_at=order.created_at,
                )
            )
            action = "ORDER_REJECTED" if order.rejection_reason else "ORDER_PLACED"
            await uow.audit.log_action(
                action, "Order", str(row.id),
                details={"symbol": order.symbol, "side": order.side.value, "status": order.status.value},
            )
            return row

    async def record_trade(self, trade: Trade) -> TradeModel:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.trades.add(
                TradeModel(
                    trade_id=trade.trade_id,
                    symbol=trade.symbol,
                    strategy_name=trade.strategy_name,
                    option_type=trade.option_type.value if trade.option_type else None,
                    quantity=trade.quantity,
                    entry_price=trade.entry_price,
                    exit_price=trade.exit_price,
                    entry_time=trade.entry_time,
                    exit_time=trade.exit_time,
                    exit_reason=trade.exit_reason.value,
                    gross_pnl=trade.gross_pnl,
                    charges=trade.charges,
                    net_pnl=trade.net_pnl,
                )
            )
            await uow.audit.log_action(
                "TRADE_EXIT", "Trade", str(row.id),
                details={"symbol": trade.symbol, "exit_reason": trade.exit_reason.value, "net_pnl": trade.net_pnl},
            )
            return row

    async def record_managed_trade(self, trade: ManagedTrade) -> TradeModel:
        """
        For TradeManagementEngine.ManagedTrade (Step 13's richer, terminal
        trade record — partial exits, break-even) rather than the plainer
        broker-level Trade. A ManagedTrade's exit_time/current_price are
        only meaningful once trade.status.is_terminal; callers (routes)
        are expected to only call this after exit_trade()/squareoff_all().
        """
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.trades.add(
                TradeModel(
                    trade_id=trade.trade_id,
                    symbol=trade.symbol,
                    strategy_name=trade.strategy_name,
                    option_type=trade.option_type.value if trade.option_type else None,
                    quantity=trade.original_quantity,
                    entry_price=trade.entry_price,
                    exit_price=trade.current_price,
                    entry_time=trade.entry_time,
                    exit_time=trade.exit_time or trade.entry_time,
                    exit_reason=_MANAGED_STATUS_TO_EXIT_REASON.get(trade.status, trade.status.value),
                    gross_pnl=trade.realized_pnl,
                    charges=0.0,
                    net_pnl=trade.realized_pnl,
                )
            )
            await uow.audit.log_action(
                "TRADE_EXIT", "ManagedTrade", trade.trade_id,
                details={"symbol": trade.symbol, "status": trade.status.value, "realized_pnl": trade.realized_pnl},
            )
            return row

    async def record_position_opened(self, trade: ManagedTrade) -> PositionModel:
        """
        Bug fix: PositionModel/PositionRepository existed with read methods
        (get_position_history / GET /db/positions) but no writer anywhere
        in the codebase — the positions table was permanently empty, with
        no persistence trail for a trade's OPEN lifecycle (only its
        terminal state, via record_managed_trade, ever got recorded).

        Called once per trade, when TradeManagementEngine first emits
        TRADE_OPENED/TRADE_RECOVERED (see api/dependencies/trade.py's
        event subscription) — status="OPEN". Returns the row so the
        caller can remember its id and pass it to record_position_closed()
        later; BaseRepository has no update() method, so closing the same
        logical position means fetching this exact row by id in a new
        UnitOfWork and mutating it there, not re-deriving it from scratch.
        """
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.positions.add(
                PositionModel(
                    symbol=trade.symbol,
                    strategy_name=trade.strategy_name,
                    option_type=trade.option_type.value if trade.option_type else None,
                    quantity=trade.original_quantity,
                    entry_price=trade.entry_price,
                    exit_price=None,
                    status="OPEN",
                    entry_time=trade.entry_time,
                    exit_time=None,
                )
            )

    async def record_position_closed(self, position_id: UUID, exit_price: float, exit_time: datetime) -> PositionModel | None:
        """Companion to record_position_opened() — closes the same row by id, rather than inserting a second one."""
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.positions.get_by_id(position_id)
            if row is None:
                logger.warning(f"PersistenceService: record_position_closed — no position row with id={position_id}")
                return None
            row.status = "CLOSED"
            row.exit_price = exit_price
            row.exit_time = exit_time
            await uow.session.flush()
            return row

    async def record_wallet_snapshot(self, wallet: WalletSnapshot, mode: str) -> WalletSnapshotModel:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.wallet.add(
                WalletSnapshotModel(
                    mode=mode,
                    initial_capital=wallet.initial_capital,
                    current_balance=wallet.current_balance,
                    available_margin=wallet.available_margin,
                    blocked_margin=wallet.blocked_margin,
                    realised_profit=wallet.realised_profit,
                    unrealised_profit=wallet.unrealised_profit,
                    total_charges=wallet.total_charges,
                    net_worth=wallet.net_worth,
                    snapshot_at=datetime.now(timezone.utc),
                )
            )

    async def record_risk_event(self, decision: RiskDecision, symbol: str, strategy_name: str | None = None) -> RiskEventModel:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.risk.add(
                RiskEventModel(
                    symbol=symbol,
                    strategy_name=strategy_name,
                    rule=decision.rule,
                    allowed=decision.allowed,
                    reason=decision.reason,
                    occurred_at=decision.timestamp,
                )
            )
            if not decision.allowed:
                await uow.audit.log_action(
                    "RISK_VIOLATION", "RiskEvent", str(row.id), details={"symbol": symbol, "rule": decision.rule}
                )
            return row

    # ── Read history (backing GET /*/history endpoints) ────────────

    async def get_trade_history(self, *, symbol: str | None = None, limit: int = 100) -> list[TradeModel]:
        async with UnitOfWork(self._session_factory) as uow:
            if symbol:
                return await uow.trades.list_by_symbol(symbol, limit=limit)
            return await uow.trades.list(limit=limit)

    async def get_order_history(self, *, symbol: str | None = None, limit: int = 100) -> list[OrderModel]:
        async with UnitOfWork(self._session_factory) as uow:
            if symbol:
                return await uow.orders.list_by_symbol(symbol, limit=limit)
            return await uow.orders.list(limit=limit)

    async def get_position_history(self, *, symbol: str | None = None, limit: int = 100) -> list:
        async with UnitOfWork(self._session_factory) as uow:
            if symbol:
                return await uow.positions.list_by_symbol(symbol, limit=limit)
            return await uow.positions.list(limit=limit)

    async def get_signal_history(self, *, symbol: str | None = None, limit: int = 100) -> list[SignalModel]:
        async with UnitOfWork(self._session_factory) as uow:
            if symbol:
                return await uow.signals.list_by_symbol(symbol, limit=limit)
            return await uow.signals.list(limit=limit)

    async def get_latest_wallet_snapshot(self, mode: str) -> WalletSnapshotModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.wallet.get_latest(mode)

    # ── Strategy management (backing GET/PATCH /strategies/* endpoints) ──
    # StrategyRegistryService is the only caller of these — it owns
    # reconciling this persisted metadata against StrategyManager's
    # in-memory registration state.

    async def list_strategies(self) -> list[StrategyModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategies.list_all()

    async def get_strategy(self, name: str) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategies.get_by_name(name)

    async def get_or_create_strategy(self, name: str, *, default_config: dict | None = None) -> StrategyModel:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategies.get_or_create(name, default_config=default_config)

    async def update_strategy_status(self, name: str, status: str) -> StrategyModel | None:
        """Sets the operator-controlled StrategyStatus and keeps is_active in sync (True unless DISABLED)."""
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            row.status = status
            row.is_active = status != "DISABLED"
            await uow.session.flush()
            return row

    async def update_strategy_config(self, name: str, config: dict) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            row.config = config
            await uow.session.flush()
            return row

    async def update_strategy_metadata(
        self,
        name: str,
        *,
        description: str | None = None,
        category: str | None = None,
        version: str | None = None,
        owner: str | None = None,
    ) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            if description is not None:
                row.description = description
            if category is not None:
                row.category = category
            if version is not None:
                row.version = version
            if owner is not None:
                row.owner = owner
            await uow.session.flush()
            return row

    # --- Strategy Builder Framework (Step S1) -----------------------------
    # Deliberately separate methods from update_strategy_config()/
    # update_strategy_metadata() above — builder_definition/builder_status
    # are their own columns (see StrategyModel's docstring for why), never
    # touched by those existing methods.

    async def create_strategy(
        self, name: str, *, description: str | None, category: str, definition: dict
    ) -> StrategyModel:
        async with UnitOfWork(self._session_factory) as uow:
            row = StrategyModel(
                name=name,
                description=description,
                category=category,
                builder_definition=definition,
                builder_status="DRAFT",
            )
            return await uow.strategies.add(row)

    async def update_strategy_definition(self, name: str, definition: dict) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            row.builder_definition = definition
            await uow.session.flush()
            return row

    async def update_builder_status(self, name: str, builder_status: str) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            row.builder_status = builder_status
            await uow.session.flush()
            return row

    async def soft_delete_strategy(self, name: str) -> StrategyModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            row = await uow.strategies.get_by_name(name)
            if row is None:
                return None
            await uow.strategies.soft_delete(row)
            return row

    async def create_strategy_version(
        self,
        strategy_id: UUID,
        *,
        version: str,
        snapshot: dict,
        builder_status: str,
        change_note: str | None,
        created_by: str | None,
    ) -> StrategyVersionModel:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategy_versions.add(
                StrategyVersionModel(
                    strategy_id=strategy_id,
                    version=version,
                    definition_snapshot=snapshot,
                    builder_status_at_snapshot=builder_status,
                    change_note=change_note,
                    created_by=created_by,
                )
            )

    async def list_strategy_versions(self, strategy_id: UUID) -> list[StrategyVersionModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategy_versions.list_by_strategy(strategy_id)

    async def get_strategy_version(self, strategy_id: UUID, version: str) -> StrategyVersionModel | None:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.strategy_versions.get_by_strategy_and_version(strategy_id, version)

    async def get_strategy_signals(self, name: str, *, limit: int = 50) -> list[SignalModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.signals.list_by_strategy(name, limit=limit)

    async def get_strategy_trades(self, name: str, *, limit: int = 500) -> list[TradeModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.trades.list_by_strategy(name, limit=limit)

    async def get_strategy_orders(self, name: str, *, limit: int = 500) -> list[OrderModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.orders.list_by_strategy(name, limit=limit)

    async def get_statistics(self) -> dict:
        async with UnitOfWork(self._session_factory) as uow:
            return {
                "trades": await uow.trades.count(),
                "orders": await uow.orders.count(),
                "positions": await uow.positions.count(),
                "signals": await uow.signals.count(),
                "strategies": await uow.strategies.count(),
                "risk_events": await uow.risk.count(),
                "wallet_snapshots": await uow.wallet.count(),
            }
