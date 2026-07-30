"""
services/trade_management_engine.py

TradeManagementEngine — owns the full post-execution lifecycle of every
open position: monitoring, target/stop-loss/trailing-stop/break-even
management, partial booking, time-based auto square-off, broker
reconciliation, and recovery.

Why does this never call IBroker.update_market_price()?
  PaperBroker and DhanBroker both already run their own simplified
  target/stop-loss/trailing check inside update_market_price() (Steps 10
  and 12) — but that logic has no concept of break-even or partial exits,
  and neither broker can be modified to add them. Calling
  update_market_price() from here would let the broker's own, simpler
  rules race against this engine's richer ones and potentially close a
  position TradeManagementEngine wanted to manage differently (e.g. move
  to break-even first). So this engine takes full, exclusive ownership of
  exit decisions and uses only close_position() — one FULL exit, the one
  broker mutation IBroker already supports — to execute them. Price
  marking instead comes from get_open_positions()'s current_price, kept
  fresh by whatever already calls update_market_price() elsewhere (e.g.
  a live tick feed) for its own simpler purposes.

Concurrency: monitor_tick() (background, via TradeMonitor) and
exit_trade()/squareoff_all() (REST-triggered) can run concurrently under
asyncio. A single lock serializes every trade-mutating code path so two
coroutines can never both decide to exit the same trade — that's what
makes "no duplicate exits" true under real concurrent access, not just
in a single-threaded test.

Step 13 enhancement additions — every existing method's behavior for a
DEFAULT trade (no multi-target ladder registered, no manual override
called) is byte-for-byte unchanged; every addition below is either a new
method or a small, additive branch in an existing one:
  - Event system (on_event/_emit) — TradeManagementEngine was the last
    engine in the codebase without one.
  - A parallel, opt-in "ladder" evaluation path for multi-target trades
    (_evaluate_target_ladder), branched to from monitor_tick() BEFORE the
    existing State Pattern dispatch — services/trade_states.py's two
    State classes are completely untouched; a trade only takes the
    ladder path if register_target_strategy() was explicitly called for
    its symbol.
  - update_stop_loss()/update_target() — manual overrides via
    StopLossStrategy/TargetStrategy (POST /trade/update-stoploss,
    /trade/update-target).
  - emergency_exit() — a forceful variant of exit_trade() that completes
    locally even if the broker call itself raises (see its own docstring
    for why this is safe and why exit_trade() deliberately still doesn't
    behave this way).
  - archive_completed_trades() — moves old terminal trades out of the
    hot _trades dict into a separate _archived dict once
    archive_after_seconds has passed; NEVER overwrites trade.status with
    TradeStatus.ARCHIVED (that would destroy the real exit reason the
    spec's own "Trade Statistics: Exit Reason" requirement needs
    preserved) — archival is tracked by which dict a trade lives in, not
    by mutating its terminal status.
  - _check_time_based_exit now distinguishes TIME_EXIT (max duration
    reached) from AUTO_SQUARE_OFF (market-close), which used to be the
    same status for both cases.
  - _mark_closed_externally's "no matching broker Trade found" fallback
    now resolves to BROKER_EXIT instead of the generic COMPLETED, a more
    descriptive terminal status for the same situation.
"""

import asyncio
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from collections.abc import Callable

from loguru import logger

from src.domain.entities.managed_trade import ManagedTrade, PartialExit
from src.domain.entities.position import ExitReason, Position
from src.domain.entities.trade_event import TradeEvent, TradeEventType
from src.domain.entities.trade_status import TradeStatus
from src.domain.interfaces.broker import IBroker
from src.domain.interfaces.stop_loss_strategy import StopLossStrategy
from src.domain.interfaces.target_strategy import TargetStrategy
from src.domain.interfaces.trade_state import TradeAction, TradeDecision, TradeState
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_states import OpenTradeState, PartiallyExitedTradeState

_IST_OFFSET = timedelta(hours=5, minutes=30)

TradeEventCallback = Callable[[TradeEvent], None]

_LADDER_RUNG_STATUSES = [TradeStatus.TARGET_1_HIT, TradeStatus.TARGET_2_HIT, TradeStatus.TARGET_3_HIT]


@dataclass(frozen=True)
class ReconcileSummary:
    adopted: list[str]
    closed_externally: list[str]
    discrepancies: list[str]


@dataclass(frozen=True)
class TradeStatistics:
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: float
    average_profit: float
    average_loss: float
    profit_factor: float
    largest_win: float
    largest_loss: float
    current_open_risk: float


class TradeManagementEngine:
    """Manages every open position's lifecycle after TradingEngine/IBroker have opened it."""

    def __init__(self, broker: IBroker, config: TradeManagementConfig) -> None:
        self._broker = broker
        self._config = config
        self._trades: dict[str, ManagedTrade] = {}  # keyed by symbol — mirrors "one open position per symbol"
        self._archived: dict[str, ManagedTrade] = {}  # keyed by trade_id — terminal trades moved out of the hot dict
        self._states: dict[TradeStatus, TradeState] = {
            TradeStatus.OPEN: OpenTradeState(config),
            TradeStatus.PARTIALLY_EXITED: PartiallyExitedTradeState(config),
        }
        self._lock = asyncio.Lock()
        self._event_callbacks: list[TradeEventCallback] = []
        self._target_ladders: dict[str, list[float]] = {}  # symbol -> full target price ladder
        self._ladder_exit_percents: dict[str, list[float]] = {}  # symbol -> % of original_quantity per rung
        self._has_reconciled_before = False  # bug fix: see reconcile()'s is_recovery — an empty _trades dict alone isn't a reliable "cold start" signal (a long-running process that archived everything looks identical)

    # ── Events ───────────────────────────────────────────────────

    def on_event(self, callback: TradeEventCallback) -> None:
        self._event_callbacks.append(callback)

    def _emit(self, event_type: TradeEventType, trade: ManagedTrade, **extra) -> None:
        payload = {"trade_id": trade.trade_id, "symbol": trade.symbol, "status": trade.status.value, **extra}
        event = TradeEvent(event_type, payload)
        logger.debug(f"TradeManagementEngine: event {event_type.value} | {payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"TradeManagementEngine: on_event callback error: {exc}")

    # ── Reconciliation / recovery ────────────────────────────────

    async def reconcile(self) -> ReconcileSummary:
        """
        Synchronizes local state with the broker's real positions.

        Also IS the recovery mechanism: on the first-ever reconcile() call
        for this engine instance, every broker position the account
        currently holds gets adopted here — for DhanBroker that means real
        positions on Dhan's servers, which survive this process restarting,
        resume being managed without any state having to have been saved
        locally.

        Bug fix: is_recovery used to be `len(self._trades) == 0`, which
        false-positives as "recovery" on a long-running process that has
        simply archived every prior trade (archive_completed_trades()
        empties _trades too, same as a real cold start would look) —
        mislabeling a normal new fill as TRADE_RECOVERED. Tracked instead
        via an explicit "has this instance ever reconciled before" flag,
        which only a genuine fresh process can have unset.
        """
        async with self._lock:
            is_recovery = not self._has_reconciled_before
            self._has_reconciled_before = True
            broker_positions = {p.symbol: p for p in await self._broker.get_open_positions()}
            adopted: list[str] = []
            closed_externally: list[str] = []
            discrepancies: list[str] = []

            for symbol, position in broker_positions.items():
                if symbol not in self._trades:
                    self._adopt_position(position, is_recovery=is_recovery)
                    adopted.append(symbol)
                    continue
                trade = self._trades[symbol]
                if trade.status.is_active and trade.original_quantity != int(position.quantity):
                    # Compared against original_quantity, NOT remaining_quantity.
                    # Bug fix: partial exits in this engine are virtual/
                    # local-only (see managed_trade.py's module docstring) —
                    # the broker's real position size stays at
                    # original_quantity for the whole active life of the
                    # trade, only dropping on a FULL exit. Comparing against
                    # remaining_quantity meant this fired a false alarm on
                    # every single trade that had ever taken a partial exit
                    # or hit a ladder rung. A genuine mismatch here (rare —
                    # e.g. a manual intervention directly on the broker) is
                    # deliberately reported but NOT auto-corrected: doing so
                    # would mean guessing how to redistribute the difference
                    # between original_quantity/remaining_quantity, which
                    # risks silently erasing real partial-exit history.
                    discrepancies.append(
                        f"{symbol}: locally tracked original qty {trade.original_quantity} "
                        f"!= broker qty {int(position.quantity)}"
                    )
                if trade.status.is_active and abs(trade.average_price - position.average_price) > 1e-6:
                    discrepancies.append(
                        f"{symbol}: locally tracked avg price {trade.average_price:.2f} "
                        f"!= broker avg price {position.average_price:.2f} — corrected to broker value"
                    )
                    # Safe to auto-correct: average_price isn't derived from
                    # any local bookkeeping this engine owns (unlike
                    # quantity, which partial exits deliberately diverge
                    # from broker truth by design) — the broker is the only
                    # real source of truth for it.
                    trade.average_price = position.average_price

            for symbol, trade in list(self._trades.items()):
                if trade.status.is_active and symbol not in broker_positions:
                    await self._mark_closed_externally(trade)
                    closed_externally.append(symbol)

            logger.info(
                f"TradeManagementEngine: reconciled | adopted={adopted} "
                f"closed_externally={closed_externally} discrepancies={len(discrepancies)}"
            )
            return ReconcileSummary(adopted=adopted, closed_externally=closed_externally, discrepancies=discrepancies)

    def _adopt_position(self, position: Position, is_recovery: bool = False) -> None:
        has_broker_levels = position.target_price > 0 and position.stop_loss_price > 0
        stop_loss_price = (
            position.stop_loss_price
            if has_broker_levels
            else position.entry_price * (1 - self._config.initial_stop_loss_percent / 100)
        )
        target_price = (
            position.target_price
            if has_broker_levels
            else position.entry_price * (1 + self._config.initial_target_percent / 100)
        )
        # Gated on has_broker_levels, NOT "trailing_stop_percent > 0" — a broker
        # position can legitimately have trailing explicitly disabled (0%),
        # which must be trusted as-is when the broker otherwise has real
        # target/stop data. Checking trailing's own value independently would
        # silently overrule a deliberate "no trailing stop" with this engine's
        # default whenever it happened to be zero for an unrelated reason.
        trailing_stop_percent = (
            position.trailing_stop_percent if has_broker_levels else self._config.initial_trailing_stop_percent
        )

        trade = ManagedTrade(
            trade_id=f"MT-{uuid.uuid4().hex[:12]}",
            symbol=position.symbol,
            strategy_name=position.strategy_name or "unknown",
            option_type=position.option_type,
            status=TradeStatus.OPEN,
            original_quantity=int(position.quantity),
            remaining_quantity=int(position.quantity),
            entry_price=position.entry_price,
            average_price=position.average_price,
            current_price=position.current_price,
            stop_loss_price=stop_loss_price,
            target_price=target_price,
            trailing_stop_percent=trailing_stop_percent,
            highest_price_since_entry=max(position.highest_price_since_entry, position.current_price),
            breakeven_triggered=False,
            entry_time=position.entry_time,
        )
        self._trades[position.symbol] = trade
        logger.info(
            f"TradeManagementEngine: adopted position | symbol={position.symbol} qty={trade.original_quantity} "
            f"entry={trade.entry_price} stop={stop_loss_price:.2f} target={target_price:.2f} "
            f"{'(recovered/broker-seeded)' if not has_broker_levels else ''}"
        )
        self._emit(
            TradeEventType.TRADE_RECOVERED if is_recovery else TradeEventType.TRADE_OPENED,
            trade,
            security_id=position.security_id,
            exchange_segment=position.exchange_segment,
        )

    async def _mark_closed_externally(self, trade: ManagedTrade) -> None:
        broker_trades = await self._broker.get_trades()
        match = next((t for t in reversed(broker_trades) if t.symbol == trade.symbol), None)
        if match is not None:
            trade.realized_pnl += (match.exit_price - trade.entry_price) * trade.remaining_quantity
            trade.current_price = match.exit_price
            trade.status = _exit_reason_to_status(match.exit_reason)
        else:
            # No matching broker Trade record found for a position that's now
            # gone — a real but undiagnosed broker-side close (e.g. manual
            # intervention on Dhan's own app/website). BROKER_EXIT names this
            # honestly instead of falling back to the generic COMPLETED.
            trade.status = TradeStatus.BROKER_EXIT
        trade.remaining_quantity = 0
        trade.exit_time = datetime.now(timezone.utc)
        logger.warning(
            f"TradeManagementEngine: '{trade.symbol}' closed externally (not via this engine) | "
            f"resolved status={trade.status.value}"
        )
        self._emit(TradeEventType.TRADE_CLOSED, trade, exit_reason=trade.status.value)

    # ── Monitoring tick ───────────────────────────────────────────

    async def monitor_tick(self) -> list[ManagedTrade]:
        """One evaluation pass over every active trade. Returns trades that changed state this tick."""
        positions_by_symbol = {p.symbol: p for p in await self._broker.get_open_positions()}
        changed: list[ManagedTrade] = []

        for symbol, trade in list(self._trades.items()):
            async with self._lock:
                if not trade.status.is_active:
                    continue

                position = positions_by_symbol.get(symbol)
                price = position.current_price if position else trade.current_price
                previous_price = trade.current_price

                if await self._check_time_based_exit(trade, price):
                    changed.append(trade)
                    continue

                if symbol in self._target_ladders:
                    if await self._evaluate_target_ladder(trade, price):
                        changed.append(trade)
                    elif price != previous_price:
                        self._emit(TradeEventType.MTM_UPDATED, trade, price=price, unrealized_pnl=trade.unrealized_pnl)
                    continue

                state = self._states.get(trade.status)
                if state is None:
                    continue
                highest_before = trade.highest_price_since_entry
                decision = state.evaluate(trade, price)
                if trade.highest_price_since_entry > highest_before:
                    self._emit(TradeEventType.TRAILING_STOP_UPDATED, trade, highest_price=trade.highest_price_since_entry)
                if await self._apply_decision(trade, decision):
                    changed.append(trade)
                elif price != previous_price:
                    self._emit(TradeEventType.MTM_UPDATED, trade, price=price, unrealized_pnl=trade.unrealized_pnl)

        return changed

    async def _check_time_based_exit(self, trade: ManagedTrade, price: float) -> bool:
        now = datetime.now(timezone.utc)
        ist_time = (now + _IST_OFFSET).time()

        if ist_time >= self._config.market_close_exit_time:
            await self._execute_full_exit(trade, price, TradeStatus.AUTO_SQUARE_OFF, "Market close auto square-off")
            return True

        if self._config.max_trade_duration_minutes > 0:
            elapsed_minutes = (now - trade.entry_time).total_seconds() / 60
            if elapsed_minutes >= self._config.max_trade_duration_minutes:
                await self._execute_full_exit(trade, price, TradeStatus.TIME_EXIT, "Maximum trade duration reached")
                return True

        return False

    async def _apply_decision(self, trade: ManagedTrade, decision: TradeDecision) -> bool:
        if decision.action is TradeAction.NONE:
            return False

        if decision.action is TradeAction.MOVE_STOP_TO_BREAKEVEN:
            # Deliberately does NOT overwrite trade.stop_loss_price — that
            # would make it numerically identical to entry_price, so a
            # later exit at that level couldn't be distinguished from an
            # ordinary STOP_LOSS_HIT (see _effective_stop_and_status,
            # which adds entry_price as its own candidate whenever
            # breakeven_triggered is set, keeping the original fixed stop
            # and the breakeven level independently comparable).
            trade.breakeven_triggered = True
            logger.info(f"TradeManagementEngine: stop moved to breakeven | symbol={trade.symbol} price={trade.entry_price}")
            self._emit(TradeEventType.TRADE_UPDATED, trade, note="breakeven_triggered")
            return True

        if decision.action is TradeAction.PARTIAL_EXIT:
            qty = decision.exit_quantity or 0
            pnl = (trade.current_price - trade.entry_price) * qty
            trade.partial_exits.append(
                PartialExit(quantity=qty, price=trade.current_price, timestamp=datetime.now(timezone.utc), pnl=pnl)
            )
            trade.remaining_quantity -= qty
            trade.realized_pnl += pnl
            trade.status = TradeStatus.PARTIALLY_EXITED
            logger.info(
                f"TradeManagementEngine: partial exit | symbol={trade.symbol} qty={qty} "
                f"price={trade.current_price} pnl={pnl:.2f} remaining={trade.remaining_quantity}"
            )
            self._emit(TradeEventType.PARTIAL_EXIT, trade, quantity=qty, pnl=pnl, remaining=trade.remaining_quantity)
            return True

        if decision.action is TradeAction.FULL_EXIT and decision.new_status is not None:
            await self._execute_full_exit(trade, trade.current_price, decision.new_status, decision.note)
            return True

        return False

    async def _execute_full_exit(self, trade: ManagedTrade, price: float, status: TradeStatus, note: str) -> None:
        try:
            await self._broker.close_position(trade.symbol, price, _status_to_exit_reason(status))
        except ValueError as exc:
            logger.warning(f"TradeManagementEngine: close_position no-op, already closed at broker | symbol={trade.symbol} {exc}")

        pnl = (price - trade.entry_price) * trade.remaining_quantity
        trade.realized_pnl += pnl
        trade.remaining_quantity = 0
        trade.current_price = price
        trade.status = status
        trade.exit_time = datetime.now(timezone.utc)
        self._target_ladders.pop(trade.symbol, None)
        self._ladder_exit_percents.pop(trade.symbol, None)
        logger.info(f"TradeManagementEngine: {status.value} | symbol={trade.symbol} price={price} pnl={pnl:.2f} note={note}")

        # A specific semantic event (TARGET_HIT/STOP_LOSS_HIT) fires ONLY for
        # statuses that have one; TRADE_CLOSED always fires exactly once as
        # the lifecycle event, never as a second copy of the specific one
        # (statuses with no specific event, e.g. MANUAL_EXIT/AUTO_SQUARE_OFF/
        # TIME_EXIT, previously fell back to TRADE_CLOSED here AND got a
        # second, identical TRADE_CLOSED emit below — fixed).
        specific_event_type = {
            TradeStatus.TARGET_HIT: TradeEventType.TARGET_HIT,
            TradeStatus.STOP_LOSS_HIT: TradeEventType.STOP_LOSS_HIT,
            TradeStatus.TRAILING_STOP_EXIT: TradeEventType.STOP_LOSS_HIT,
            TradeStatus.BREAKEVEN_EXIT: TradeEventType.STOP_LOSS_HIT,
        }.get(status)
        if specific_event_type is not None:
            self._emit(specific_event_type, trade, price=price, pnl=pnl, note=note)
        self._emit(TradeEventType.TRADE_CLOSED, trade, price=price, pnl=pnl, exit_reason=status.value)

    # ── Multi-target ladder (opt-in — see module docstring) ────────

    async def register_target_strategy(self, symbol: str, strategy: TargetStrategy) -> None:
        """
        Opts a trade into a multi-target ladder — monitor_tick() takes the
        ladder path for it from now on.

        async + lock-acquiring, matching every other trade-mutating public
        method (exit_trade/squareoff_all/emergency_exit/update_stop_loss/
        update_target) — this used to be a plain sync method with no lock,
        a real race against monitor_tick()/reconcile() mutating the same
        trade concurrently. update_target() (already inside the lock when
        it needs this) calls _register_target_strategy_locked() directly
        instead, since asyncio.Lock isn't reentrant.
        """
        async with self._lock:
            self._register_target_strategy_locked(symbol, strategy)

    def _register_target_strategy_locked(self, symbol: str, strategy: TargetStrategy) -> None:
        trade = self._trades.get(symbol)
        if trade is None or not trade.status.is_active:
            raise ValueError(f"No active trade for symbol '{symbol}'")

        ladder = strategy.targets(trade)
        if not ladder:
            raise ValueError(f"TargetStrategy '{strategy.name}' produced an empty ladder")
        if len(ladder) > len(_LADDER_RUNG_STATUSES):
            # _LADDER_RUNG_STATUSES has exactly 3 entries (TARGET_1_HIT/
            # TARGET_2_HIT/TARGET_3_HIT) — a longer ladder would reuse
            # TARGET_3_HIT for every rung past index 2, and since that
            # status is terminal in TradeStatus.is_active, the trade would
            # silently stop being monitored mid-ladder with quantity still
            # open. Reject instead of silently corrupting monitoring.
            raise ValueError(
                f"TargetStrategy '{strategy.name}' produced a {len(ladder)}-rung ladder — "
                f"this engine supports at most {len(_LADDER_RUNG_STATUSES)} rungs"
            )

        self._target_ladders[symbol] = ladder
        self._ladder_exit_percents[symbol] = [
            strategy.exit_percent_for_rung(i, len(ladder)) for i in range(len(ladder))
        ]
        trade.target_index = 0
        trade.target_price = ladder[0]
        logger.info(f"TradeManagementEngine: target ladder registered | symbol={symbol} strategy={strategy.name} ladder={ladder}")

    async def _evaluate_target_ladder(self, trade: ManagedTrade, price: float) -> bool:
        trade.current_price = price
        trade.highest_price_since_entry = max(trade.highest_price_since_entry, price)

        effective_stop, stop_status = _effective_stop_and_status_public(trade)
        if price <= effective_stop:
            await self._execute_full_exit(trade, price, stop_status, "Stop hit (ladder)")
            return True

        ladder = self._target_ladders[trade.symbol]
        percents = self._ladder_exit_percents[trade.symbol]
        rung = trade.target_index
        if rung >= len(ladder) or price < ladder[rung]:
            return False

        is_final_rung = rung == len(ladder) - 1
        if is_final_rung:
            await self._execute_full_exit(trade, price, TradeStatus.TARGET_HIT, f"Final target rung {rung + 1} reached")
            return True

        qty = round(trade.original_quantity * percents[rung] / 100)
        qty = max(1, min(qty, trade.remaining_quantity - 1))  # never book the whole remaining size on a non-final rung
        pnl = (price - trade.entry_price) * qty
        rung_status = _LADDER_RUNG_STATUSES[min(rung, 2)]
        trade.partial_exits.append(
            PartialExit(quantity=qty, price=price, timestamp=datetime.now(timezone.utc), pnl=pnl, reason=rung_status.value)
        )
        trade.remaining_quantity -= qty
        trade.realized_pnl += pnl
        trade.status = rung_status
        trade.target_index += 1
        trade.target_price = ladder[trade.target_index]
        logger.info(
            f"TradeManagementEngine: target ladder rung hit | symbol={trade.symbol} rung={rung + 1} "
            f"qty={qty} price={price} pnl={pnl:.2f} next_target={trade.target_price}"
        )
        self._emit(TradeEventType.TARGET_HIT, trade, rung=rung + 1, quantity=qty, pnl=pnl, next_target=trade.target_price)
        self._emit(TradeEventType.PARTIAL_EXIT, trade, quantity=qty, pnl=pnl, remaining=trade.remaining_quantity)
        return True

    async def set_trailing_stop_percent(self, symbol: str, percent: float) -> None:
        """
        Sets ManagedTrade.trailing_stop_percent directly — the field
        _effective_stop_and_status (trade_states.py) and its duplicate here
        (_effective_stop_and_status_public) actually re-evaluate every
        tick. update_stop_loss() intentionally isn't reused for this: it
        calls strategy.calculate(trade) exactly once and overwrites
        stop_loss_price with that single number, which does NOT make a
        trade trail going forward — this method is the one that does.
        Same async+lock discipline as register_target_strategy().
        """
        async with self._lock:
            trade = self._trades.get(symbol)
            if trade is None or not trade.status.is_active:
                raise ValueError(f"No active trade for symbol '{symbol}'")
            old = trade.trailing_stop_percent
            trade.trailing_stop_percent = percent
            logger.info(f"TradeManagementEngine: trailing stop percent updated | symbol={symbol} {old:.2f}% -> {percent:.2f}%")
            self._emit(TradeEventType.TRADE_UPDATED, trade, field="trailing_stop_percent", old=old, new=percent)

    # ── Manual actions ────────────────────────────────────────────

    async def exit_trade(self, trade_id: str, quantity: int | None = None) -> ManagedTrade:
        async with self._lock:
            trade = self._require_trade(trade_id)
            if not trade.status.is_active:
                raise ValueError(f"Trade '{trade_id}' is not active (status={trade.status.value})")

            price = trade.current_price
            if quantity is not None and 0 < quantity < trade.remaining_quantity:
                pnl = (price - trade.entry_price) * quantity
                trade.partial_exits.append(
                    PartialExit(quantity=quantity, price=price, timestamp=datetime.now(timezone.utc), pnl=pnl)
                )
                trade.remaining_quantity -= quantity
                trade.realized_pnl += pnl
                trade.status = TradeStatus.PARTIALLY_EXITED
                logger.info(f"TradeManagementEngine: manual partial exit | symbol={trade.symbol} qty={quantity}")
                self._emit(TradeEventType.PARTIAL_EXIT, trade, quantity=quantity, pnl=pnl, remaining=trade.remaining_quantity)
            else:
                await self._execute_full_exit(trade, price, TradeStatus.MANUAL_EXIT, "Manual exit requested")
            return trade

    async def squareoff_all(self) -> list[ManagedTrade]:
        async with self._lock:
            active = [t for t in self._trades.values() if t.status.is_active]
            for trade in active:
                await self._execute_full_exit(trade, trade.current_price, TradeStatus.MANUAL_EXIT, "Square-off-all requested")
            return active

    async def emergency_exit(self, trade_id: str) -> ManagedTrade:
        """
        Forces a trade closed LOCALLY even if the broker call itself
        raises — unlike exit_trade()/_execute_full_exit(), which only
        tolerates a narrow ValueError ("already closed at broker") and
        otherwise lets a broker exception propagate. An emergency exit's
        entire point is "stop tracking/risking this NOW regardless of
        broker state" (spec: "Gracefully handle: Broker Disconnect...
        Unexpected Broker Response") — the discrepancy this can create
        (broker still shows the position open) is exactly what the next
        reconcile() call surfaces and logs, not silently hidden.
        """
        async with self._lock:
            trade = self._require_trade(trade_id)
            if not trade.status.is_active:
                raise ValueError(f"Trade '{trade_id}' is not active (status={trade.status.value})")

            price = trade.current_price
            try:
                await self._broker.close_position(trade.symbol, price, ExitReason.EMERGENCY_EXIT)
            except Exception as exc:
                logger.error(
                    f"TradeManagementEngine: EMERGENCY EXIT — broker close_position failed, "
                    f"closing locally anyway | symbol={trade.symbol} error={exc}"
                )

            pnl = (price - trade.entry_price) * trade.remaining_quantity
            trade.realized_pnl += pnl
            trade.remaining_quantity = 0
            trade.status = TradeStatus.EMERGENCY_EXIT
            trade.exit_time = datetime.now(timezone.utc)
            self._target_ladders.pop(trade.symbol, None)
            self._ladder_exit_percents.pop(trade.symbol, None)
            logger.warning(f"TradeManagementEngine: EMERGENCY_EXIT completed | symbol={trade.symbol} pnl={pnl:.2f}")
            self._emit(TradeEventType.TRADE_CLOSED, trade, price=price, pnl=pnl, exit_reason="EMERGENCY_EXIT")
            return trade

    async def update_stop_loss(
        self, trade_id: str, strategy: StopLossStrategy | None = None, absolute_price: float | None = None
    ) -> ManagedTrade:
        async with self._lock:
            trade = self._require_trade(trade_id)
            if not trade.status.is_active:
                raise ValueError(f"Trade '{trade_id}' is not active (status={trade.status.value})")

            new_stop = absolute_price if absolute_price is not None else strategy.calculate(trade) if strategy else None
            if new_stop is None:
                raise ValueError("Either a strategy or an absolute_price is required")

            old_stop = trade.stop_loss_price
            trade.stop_loss_price = new_stop
            logger.info(f"TradeManagementEngine: stop-loss updated | symbol={trade.symbol} {old_stop:.2f} -> {new_stop:.2f}")
            self._emit(TradeEventType.TRADE_UPDATED, trade, field="stop_loss_price", old=old_stop, new=new_stop)
            return trade

    async def update_target(
        self, trade_id: str, strategy: TargetStrategy | None = None, absolute_price: float | None = None
    ) -> ManagedTrade:
        async with self._lock:
            trade = self._require_trade(trade_id)
            if not trade.status.is_active:
                raise ValueError(f"Trade '{trade_id}' is not active (status={trade.status.value})")

            if absolute_price is not None:
                old_target = trade.target_price
                trade.target_price = absolute_price
                self._target_ladders.pop(trade.symbol, None)
                self._ladder_exit_percents.pop(trade.symbol, None)
                logger.info(f"TradeManagementEngine: target updated | symbol={trade.symbol} {old_target:.2f} -> {absolute_price:.2f}")
                self._emit(TradeEventType.TRADE_UPDATED, trade, field="target_price", old=old_target, new=absolute_price)
                return trade

            if strategy is None:
                raise ValueError("Either a strategy or an absolute_price is required")

            if len(strategy.targets(trade)) > 1:
                self._register_target_strategy_locked(trade.symbol, strategy)
            else:
                old_target = trade.target_price
                trade.target_price = strategy.targets(trade)[0]
                self._target_ladders.pop(trade.symbol, None)
                self._ladder_exit_percents.pop(trade.symbol, None)
                self._emit(TradeEventType.TRADE_UPDATED, trade, field="target_price", old=old_target, new=trade.target_price)
            return trade

    # ── Archival ─────────────────────────────────────────────────

    def archive_completed_trades(self, older_than_seconds: float | None = None) -> list[ManagedTrade]:
        """
        Moves terminal trades whose exit_time is older than
        archive_after_seconds (or the override) out of the hot _trades
        dict into _archived. Never overwrites trade.status — the real
        exit reason (TARGET_HIT, STOP_LOSS_HIT, ...) is preserved
        forever; "archived" is tracked by which dict a trade lives in.
        Callers are expected to have already persisted a trade (e.g. via
        PersistenceService.record_managed_trade()) before it ages out of
        this in-memory dict, or its detail is only in the database from
        then on — exactly the intended trade-off (bounded memory, the
        database is the permanent record).
        """
        threshold = older_than_seconds if older_than_seconds is not None else self._config.archive_after_seconds
        now = datetime.now(timezone.utc)
        archived: list[ManagedTrade] = []

        for symbol, trade in list(self._trades.items()):
            if not trade.status.is_terminal or trade.exit_time is None:
                continue
            if (now - trade.exit_time).total_seconds() < threshold:
                continue
            del self._trades[symbol]
            self._archived[trade.trade_id] = trade
            archived.append(trade)
            self._emit(TradeEventType.TRADE_ARCHIVED, trade)

        if archived:
            logger.info(f"TradeManagementEngine: archived {len(archived)} trade(s): {[t.symbol for t in archived]}")
        return archived

    # ── Read accessors ────────────────────────────────────────────

    def get_open_trades(self) -> list[ManagedTrade]:
        return [t for t in self._trades.values() if t.status.is_active]

    def get_trade_history(self, include_archived: bool = True) -> list[ManagedTrade]:
        history = [t for t in self._trades.values() if t.status.is_terminal]
        if include_archived:
            history.extend(self._archived.values())
        return history

    def get_trade(self, trade_id: str) -> ManagedTrade | None:
        trade = next((t for t in self._trades.values() if t.trade_id == trade_id), None)
        return trade if trade is not None else self._archived.get(trade_id)

    def _require_trade(self, trade_id: str) -> ManagedTrade:
        trade = self.get_trade(trade_id)
        if trade is None:
            raise ValueError(f"No trade with id '{trade_id}'")
        return trade

    def get_statistics(self) -> TradeStatistics:
        completed = self.get_trade_history()
        pnls = [t.total_pnl for t in completed]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        open_risk = sum(t.open_risk for t in self.get_open_trades())

        if gross_loss > 0:
            profit_factor = gross_profit / gross_loss
        else:
            profit_factor = float("inf") if gross_profit > 0 else 0.0

        return TradeStatistics(
            total_trades=len(completed),
            winning_trades=len(wins),
            losing_trades=len(losses),
            win_rate_percent=(len(wins) / len(completed) * 100) if completed else 0.0,
            average_profit=(gross_profit / len(wins)) if wins else 0.0,
            average_loss=(gross_loss / len(losses)) if losses else 0.0,
            profit_factor=profit_factor,
            largest_win=max(pnls, default=0.0),
            largest_loss=min(pnls, default=0.0),
            current_open_risk=open_risk,
        )


def _status_to_exit_reason(status: TradeStatus) -> ExitReason:
    return {
        TradeStatus.TARGET_HIT: ExitReason.TARGET,
        TradeStatus.STOP_LOSS_HIT: ExitReason.STOP_LOSS,
        TradeStatus.BREAKEVEN_EXIT: ExitReason.BREAKEVEN,
        TradeStatus.TRAILING_STOP_EXIT: ExitReason.TRAILING_STOP,
        TradeStatus.MANUAL_EXIT: ExitReason.MANUAL,
        TradeStatus.AUTO_SQUARE_OFF: ExitReason.MARKET_CLOSE,
        TradeStatus.TIME_EXIT: ExitReason.TIME_EXIT,
        TradeStatus.BROKER_EXIT: ExitReason.BROKER_EXIT,
        TradeStatus.SYSTEM_EXIT: ExitReason.SYSTEM_EXIT,
        TradeStatus.EMERGENCY_EXIT: ExitReason.EMERGENCY_EXIT,
    }.get(status, ExitReason.MANUAL)


def _exit_reason_to_status(reason: ExitReason) -> TradeStatus:
    return {
        ExitReason.TARGET: TradeStatus.TARGET_HIT,
        ExitReason.STOP_LOSS: TradeStatus.STOP_LOSS_HIT,
        ExitReason.BREAKEVEN: TradeStatus.BREAKEVEN_EXIT,
        ExitReason.TRAILING_STOP: TradeStatus.TRAILING_STOP_EXIT,
        ExitReason.MANUAL: TradeStatus.MANUAL_EXIT,
        ExitReason.MARKET_CLOSE: TradeStatus.AUTO_SQUARE_OFF,
        ExitReason.TIME_EXIT: TradeStatus.TIME_EXIT,
        ExitReason.BROKER_EXIT: TradeStatus.BROKER_EXIT,
        ExitReason.SYSTEM_EXIT: TradeStatus.SYSTEM_EXIT,
        ExitReason.EMERGENCY_EXIT: TradeStatus.EMERGENCY_EXIT,
    }.get(reason, TradeStatus.COMPLETED)


def _effective_stop_and_status_public(trade: ManagedTrade) -> tuple[float, TradeStatus]:
    """
    Same resolution as services/trade_states.py::_effective_stop_and_status
    (tightest of fixed/breakeven/trailing) — duplicated as a tiny, pure
    function rather than importing that module's private helper, since
    trade_states.py deliberately keeps it undecorated/private to its own
    two State classes. Both implementations are covered by the same
    equivalence test (see the test suite) to guarantee they never drift.
    """
    candidates: list[tuple[float, TradeStatus]] = [(trade.stop_loss_price, TradeStatus.STOP_LOSS_HIT)]
    if trade.breakeven_triggered:
        candidates.append((trade.entry_price, TradeStatus.BREAKEVEN_EXIT))
    if trade.trailing_stop_percent > 0 and trade.highest_price_since_entry > trade.entry_price:
        trailing_price = trade.highest_price_since_entry * (1 - trade.trailing_stop_percent / 100)
        candidates.append((trailing_price, TradeStatus.TRAILING_STOP_EXIT))
    return max(candidates, key=lambda c: c[0])
