"""
services/strategy_registry_service.py

StrategyRegistryService is the single thing Strategy Management routes
depend on (api/dependencies/strategy.py) — the same "no controller
accesses repositories/engines directly" rule PersistenceService already
enforces for persisted trading data.

It reconciles two things that otherwise know nothing about each other:
  - StrategyManager (services/strategy_manager.py) — which strategies are
    actually registered, in-process, able to receive on_new_candle().
  - PersistenceService's `strategies` table — the operator-facing record
    of status/config/metadata, which outlives any single process restart.

`StrategyHealth` is deliberately never persisted (see
domain/entities/strategy_status.py) — it's recomputed here, on every
read, purely from those two real facts (persisted StrategyStatus x
whether StrategyManager actually has a live instance). A strategy whose
DB row says RUNNING but has no in-process instance is reported ERROR,
not silently treated as healthy — that mismatch is a real integration
gap worth surfacing, not hiding.

No signal generation, indicator math, or decision logic lives here —
this only reads/writes metadata and reads persisted history rows.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from uuid import UUID

from loguru import logger

from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.strategy_status import StrategyHealth, StrategyStatus
from src.infrastructure.database.models.trading import SignalModel, StrategyModel, StrategyVersionModel
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.persistence_service import PersistenceService
from src.services.strategy_manager import StrategyManager

_VALID_TRANSITIONS: dict[str, set[StrategyStatus]] = {
    "enable": {StrategyStatus.INITIALIZING, StrategyStatus.DISABLED, StrategyStatus.PAUSED},
    "disable": {
        StrategyStatus.INITIALIZING,
        StrategyStatus.RUNNING,
        StrategyStatus.PAUSED,
        StrategyStatus.WAITING,
    },
    "pause": {StrategyStatus.RUNNING, StrategyStatus.WAITING},
    "resume": {StrategyStatus.PAUSED},
}


class StrategyActionError(ValueError):
    """An enable/disable/pause/resume action was requested from a status that doesn't allow it."""


class StrategyConfigError(ValueError):
    """A config update failed backend validation."""


class StrategyBuilderError(ValueError):
    """
    Strategy Builder Framework (Step S1) — an authoring action (create/
    clone/publish/deploy/archive/delete/version) was requested that the
    current builder_status or a naming conflict doesn't allow.
    """


# builder_status transitions this service enforces. Distinct from
# _VALID_TRANSITIONS above, which governs the unrelated `status` column.
_BUILDER_TRANSITIONS: dict[str, set[str]] = {
    "mark_ready": {"VALIDATED"},
    "publish": {"VALIDATED", "READY", "PUBLISHED"},
    "deploy": {"PUBLISHED"},
    "go_live": {"PUBLISHED", "PAPER_TRADING"},
}


@dataclass(frozen=True, slots=True)
class StrategyView:
    id: UUID
    name: str
    description: str | None
    category: str
    version: str
    owner: str | None
    status: StrategyStatus
    health: StrategyHealth
    is_registered: bool
    config: StrategyConfig
    created_at: datetime
    updated_at: datetime
    # Strategy Builder Framework (Step S1) additions. Deliberately not
    # added to StrategyResponse/the existing GET /strategies contract —
    # only the new builder routes' response schema reads these off this
    # same view, so the pre-existing frontend Strategy Management page's
    # contract is byte-for-byte unchanged.
    builder_definition: dict | None = None
    builder_status: str = "DRAFT"


@dataclass(frozen=True, slots=True)
class StrategyValidationResult:
    valid: bool
    errors: list[str]
    warnings: list[str]


@dataclass(frozen=True, slots=True)
class StrategyVersionView:
    id: UUID
    strategy_id: UUID
    version: str
    definition_snapshot: dict
    builder_status_at_snapshot: str
    change_note: str | None
    created_by: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StrategyStatistics:
    strategy_name: str
    signals_generated: int
    approved: int | None  # null: Decision Engine doesn't persist per-signal approve/reject outcomes yet
    rejected: int | None
    executed: int
    success_rate: float | None
    win_ratio: float | None
    avg_holding_time_seconds: float | None
    avg_profit: float | None
    avg_loss: float | None
    last_execution: datetime | None


def _compute_health(status: StrategyStatus, is_registered: bool) -> StrategyHealth:
    if status == StrategyStatus.DISABLED:
        return StrategyHealth.OFFLINE
    if status == StrategyStatus.PAUSED:
        return StrategyHealth.WARNING
    # RUNNING / WAITING / INITIALIZING: healthy only if a live in-process
    # instance actually backs the declared status.
    return StrategyHealth.HEALTHY if is_registered else StrategyHealth.ERROR


def _to_view(row: StrategyModel, registered_names: set[str]) -> StrategyView:
    status = StrategyStatus(row.status)
    is_registered = row.name in registered_names
    return StrategyView(
        id=row.id,
        name=row.name,
        description=row.description,
        category=row.category,
        version=row.version,
        owner=row.owner,
        status=status,
        health=_compute_health(status, is_registered),
        is_registered=is_registered,
        config=StrategyConfig.from_dict(row.config or {}),
        created_at=row.created_at,
        updated_at=row.updated_at,
        builder_definition=row.builder_definition,
        builder_status=row.builder_status,
    )


def _to_version_view(row: StrategyVersionModel) -> StrategyVersionView:
    return StrategyVersionView(
        id=row.id,
        strategy_id=row.strategy_id,
        version=row.version,
        definition_snapshot=row.definition_snapshot,
        builder_status_at_snapshot=row.builder_status_at_snapshot,
        change_note=row.change_note,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _bump_version(current: str) -> str:
    """'1.0.0' -> '1.1.0'; tolerates any non-conforming string by falling back to appending '.1'."""
    parts = current.split(".")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        major, minor, patch = (int(p) for p in parts)
        return f"{major}.{minor + 1}.0"
    return f"{current}.1"


def validate_definition(definition: dict) -> StrategyValidationResult:
    """
    Pure, no persistence side effect — module-level so it's directly unit
    testable without a service/DB. Deliberately structural-only (no entry
    rule / no exit rule / a block missing its type / non-dict params /
    duplicate blocks) — NOT per-rule-type parameter requirements, since
    that would require the backend to know the same rule-type catalog the
    frontend owns (`rule-catalog.constants.ts`), which doesn't exist
    server-side and isn't implemented per this step's own "framework
    only, do not implement indicators now" scope. "Circular Dependencies"
    is not checked — this schema is a flat block list per section with no
    cross-block references, so there is no graph for a cycle to exist in.
    """
    errors: list[str] = []
    warnings: list[str] = []

    def _check_section(key: str, label: str) -> list[dict]:
        blocks = (definition.get(key) or {}).get("blocks", [])
        seen: set[str] = set()
        for block in blocks:
            block_type = block.get("type")
            if not block_type:
                errors.append(f"A rule block in {label} is missing a type.")
                continue
            params = block.get("params")
            if params is not None and not isinstance(params, dict):
                errors.append(f"Rule block '{block_type}' in {label} has invalid parameters.")
                continue
            dedup_key = f"{block_type}:{json.dumps(params or {}, sort_keys=True)}"
            if dedup_key in seen:
                warnings.append(f"Duplicate rule '{block_type}' in {label}.")
            seen.add(dedup_key)
        return blocks

    entry_blocks = _check_section("entry_rules", "Entry Rules")
    _check_section("confirmation_rules", "Confirmation Rules")
    exit_blocks = _check_section("exit_rules", "Exit Rules")

    if not entry_blocks:
        errors.append("At least one Entry Rule is required.")
    if not exit_blocks:
        errors.append("At least one Exit Rule is required.")

    return StrategyValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)


class StrategyRegistryService:
    def __init__(
        self,
        manager: StrategyManager,
        persistence: PersistenceService,
        default_config: StrategyConfig,
        *,
        runtime: LiveStrategyRuntime | None = None,
        underlying_registry: IndexUnderlyingRegistry | None = None,
    ) -> None:
        self._manager = manager
        self._persistence = persistence
        self._default_config = default_config
        # Instrument Selection & Option Resolution Framework — optional collaborator, same
        # shape as `runtime`. Only used by _ensure_symbol_from_underlying() below.
        self._underlying_registry = underlying_registry
        # Optional collaborator, same shape as TradingOrchestrator's own
        # live_signal_router=None — deploy()/go_live()/pause_deployment()/
        # resume_deployment()/archive()/delete() call into it at the right
        # lifecycle points (see each method) so a deployed strategy
        # actually becomes reachable by real candles, not just a DB flag.
        self._runtime = runtime

    def _symbol_of(self, current: StrategyView) -> str | None:
        return ((current.builder_definition or {}).get("market_selection") or {}).get("symbol")

    async def _ensure_symbol_from_underlying(self, current: StrategyView) -> StrategyView:
        """Instrument Selection & Option Resolution Framework: the frontend never knows a raw
        Dhan security_id by design (see IndexUnderlyingRegistry's own docstring — "store
        security_ids internally only") — once a strategy has `underlying` set, this derives
        and persists market_selection.symbol from that underlying's real Dhan scrip id,
        silently, so _symbol_of()'s existing check keeps working unchanged. Never overrides an
        explicit/legacy symbol already present. Uses a direct persistence write, NOT
        update_definition() — that method reverts VALIDATED/READY/PUBLISHED back to DRAFT on
        any definition change, which is correct for a real edit but wrong for this invisible
        housekeeping fill-in (it would break deploy()'s own builder_status check immediately
        after calling this)."""
        if self._underlying_registry is None:
            return current
        definition = current.builder_definition or {}
        market_selection = definition.get("market_selection") or {}
        if market_selection.get("symbol"):
            return current
        underlying_code = market_selection.get("underlying")
        if not underlying_code:
            return current
        underlying_def = self._underlying_registry.get_by_code(underlying_code)
        if underlying_def is None:
            return current
        updated_definition = {**definition, "market_selection": {**market_selection, "symbol": str(underlying_def.dhan_scrip)}}
        row = await self._persistence.update_strategy_definition(current.name, updated_definition)
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    def _market_selection_valid_for_options(self, current: StrategyView) -> str | None:
        """Instrument Selection & Option Resolution Framework — an additive check alongside
        _symbol_of()'s existing one (which still governs the candle-feed instrument, unchanged).
        Returns an error string, or None if valid. UNDERLYING/FUTURES trading_instrument choices
        don't need strike/expiry selection at all; a strategy still only using the old bare
        symbol (trading_instrument unset) has nothing new here to validate — this only fires
        for strategies that opted into OPTIONS, so a deploy-time gap can never surface later as
        a silent resolution failure at signal time."""
        market_selection = (current.builder_definition or {}).get("market_selection") or {}
        if market_selection.get("trading_instrument") != "OPTIONS":
            return None
        missing = [f for f in ("option_direction", "strike_selection", "expiry_selection") if not market_selection.get(f)]
        if missing:
            return f"market_selection.{missing[0]} is required when trading_instrument is OPTIONS"
        if market_selection.get("strike_selection") == "CUSTOM_OFFSET" and market_selection.get("strike_custom_offset") is None:
            return "market_selection.strike_custom_offset is required when strike_selection is CUSTOM_OFFSET"
        if market_selection.get("expiry_selection") == "CUSTOM" and not market_selection.get("expiry_custom_date"):
            return "market_selection.expiry_custom_date is required when expiry_selection is CUSTOM"
        return None

    async def _reconcile(self) -> set[str]:
        """Ensures every in-process-registered strategy has a DB row (INITIALIZING, Settings-sourced default config). Returns the registered-name set."""
        registered_names = set(self._manager.list_strategies())
        for name in registered_names:
            await self._persistence.get_or_create_strategy(name, default_config=self._default_config.to_dict())
        return registered_names

    async def list_strategies(self) -> list[StrategyView]:
        registered_names = await self._reconcile()
        rows = await self._persistence.list_strategies()
        return [_to_view(row, registered_names) for row in rows]

    async def get_strategy(self, name: str) -> StrategyView | None:
        registered_names = await self._reconcile()
        row = await self._persistence.get_strategy(name)
        if row is None:
            return None
        return _to_view(row, registered_names)

    async def recover_deployed_strategies(self) -> dict:
        """
        Called once at startup (see RecoveryService.recover()) — re-registers
        every PAPER_TRADING/LIVE_TRADING strategy into the runtime.

        Honestly scoped: candle history begins cold every time, identical
        to a fresh deploy. There is no candle-history backfill mechanism
        anywhere in this codebase (not even for the already-shipped
        LiveSignalRouter) — this is a re-subscription, not a state
        restoration. Per-row try/except so one bad row can never abort
        recovering the rest.
        """
        registered, skipped = 0, 0
        if self._runtime is None:
            return {"registered": 0, "skipped": 0}

        rows = await self._persistence.list_strategies()
        for row in rows:
            if row.builder_status not in {"PAPER_TRADING", "LIVE_TRADING"}:
                continue
            symbol = ((row.builder_definition or {}).get("market_selection") or {}).get("symbol")
            try:
                ok = self._runtime.register(row.name, definition=row.builder_definition or {}, symbol=symbol, is_recovery=True)
            except Exception as exc:
                logger.error(f"StrategyRegistryService: recovery failed for '{row.name}': {exc}")
                ok = False
            registered += int(ok)
            skipped += int(not ok)

        logger.info(f"StrategyRegistryService: recovery complete | registered={registered} skipped={skipped}")
        return {"registered": registered, "skipped": skipped}

    async def _apply_transition(self, name: str, action: str, target_status: StrategyStatus) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.status not in _VALID_TRANSITIONS[action]:
            raise StrategyActionError(
                f"Cannot {action} strategy '{name}' from status {current.status.value}"
            )
        row = await self._persistence.update_strategy_status(name, target_status.value)
        assert row is not None
        logger.info(f"StrategyRegistryService: '{name}' {current.status.value} -> {target_status.value} ({action})")
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def enable(self, name: str) -> StrategyView:
        return await self._apply_transition(name, "enable", StrategyStatus.RUNNING)

    async def disable(self, name: str) -> StrategyView:
        return await self._apply_transition(name, "disable", StrategyStatus.DISABLED)

    async def pause(self, name: str) -> StrategyView:
        return await self._apply_transition(name, "pause", StrategyStatus.PAUSED)

    async def resume(self, name: str) -> StrategyView:
        return await self._apply_transition(name, "resume", StrategyStatus.RUNNING)

    async def update_config(self, name: str, patch: dict) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)

        merged = current.config.to_dict()
        merged.update({k: v for k, v in patch.items() if v is not None})
        config = StrategyConfig.from_dict(merged)

        if config.priority < 0:
            raise StrategyConfigError("priority must be >= 0")
        if config.max_positions < 1:
            raise StrategyConfigError("max_positions must be >= 1")
        if config.max_trades_per_day < 1:
            raise StrategyConfigError("max_trades_per_day must be >= 1")
        if config.cooldown_seconds < 0:
            raise StrategyConfigError("cooldown_seconds must be >= 0")

        row = await self._persistence.update_strategy_config(name, config.to_dict())
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def get_statistics(self, name: str) -> StrategyStatistics:
        trades = await self._persistence.get_strategy_trades(name, limit=10000)
        orders = await self._persistence.get_strategy_orders(name, limit=10000)
        signals = await self._persistence.get_strategy_signals(name, limit=10000)

        wins = [t for t in trades if t.net_pnl > 0]
        losses = [t for t in trades if t.net_pnl < 0]
        win_ratio = (len(wins) / len(trades) * 100.0) if trades else None
        holding_times = [(t.exit_time - t.entry_time).total_seconds() for t in trades]

        last_trade_exit = max((t.exit_time for t in trades), default=None)
        last_order_placed = max((o.placed_at for o in orders), default=None)
        last_execution = max(filter(None, [last_trade_exit, last_order_placed]), default=None)

        return StrategyStatistics(
            strategy_name=name,
            signals_generated=len(signals),
            approved=None,
            rejected=None,
            executed=len(trades),
            success_rate=win_ratio,
            win_ratio=win_ratio,
            avg_holding_time_seconds=mean(holding_times) if holding_times else None,
            avg_profit=mean(t.net_pnl for t in wins) if wins else None,
            avg_loss=mean(t.net_pnl for t in losses) if losses else None,
            last_execution=last_execution,
        )

    async def get_recent_signals(self, name: str, *, limit: int = 50) -> list[SignalModel]:
        return await self._persistence.get_strategy_signals(name, limit=limit)

    async def get_all_recent_signals(self, *, limit: int = 50) -> list[SignalModel]:
        return await self._persistence.get_signal_history(limit=limit)

    # --- Strategy Builder Framework (Step S1) -----------------------------
    # Extends this same service/singleton rather than a parallel class —
    # every method below reuses get_strategy()/enable()/disable()/pause()/
    # resume() above wherever the action overlaps with an existing one.
    # No audit logging here — this service only reads/writes metadata,
    # same discipline as the rest of the class; the routes that call these
    # methods are responsible for pairing each call with an
    # AuditService.log_strategy_event(), matching how execution.py already
    # pairs PersistenceService and AuditService calls at the route layer.

    async def create_strategy(self, name: str, *, description: str | None, category: str, definition: dict) -> StrategyView:
        if await self._persistence.get_strategy(name) is not None:
            raise StrategyBuilderError(f"A strategy named '{name}' already exists")
        row = await self._persistence.create_strategy(name, description=description, category=category, definition=definition)
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def update_definition(self, name: str, definition: dict) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        row = await self._persistence.update_strategy_definition(name, definition)
        assert row is not None
        # An edit invalidates any prior validation/publication — the one
        # real state-machine rule for builder_status worth enforcing here.
        if current.builder_status in {"VALIDATED", "READY", "PUBLISHED"}:
            row = await self._persistence.update_builder_status(name, "DRAFT")
            assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def validate(self, name: str) -> StrategyValidationResult:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        result = validate_definition(current.builder_definition or {})
        if result.valid:
            await self._persistence.update_builder_status(name, "VALIDATED")
        return result

    async def mark_ready(self, name: str) -> StrategyView:
        return await self._apply_builder_transition(name, "mark_ready", "READY")

    async def publish(self, name: str, *, change_note: str | None = None, created_by: str | None = None) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.builder_status not in _BUILDER_TRANSITIONS["publish"]:
            raise StrategyBuilderError(f"Cannot publish strategy '{name}' from builder status {current.builder_status}")
        # Status flips to PUBLISHED *before* the snapshot, not after — the
        # version's builder_status_at_snapshot must record what this
        # version actually became (PUBLISHED), not the pre-publish status,
        # so rollback_version() below can trust it as the restore target.
        row = await self._persistence.update_builder_status(name, "PUBLISHED")
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        published = _to_view(row, registered_names)
        await self._snapshot_version(published, change_note=change_note, created_by=created_by)
        refreshed = await self.get_strategy(name)  # _snapshot_version bumps `version` — reflect it in the response
        assert refreshed is not None
        return refreshed

    async def deploy(self, name: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.builder_status not in _BUILDER_TRANSITIONS["deploy"]:
            raise StrategyBuilderError(f"Cannot deploy strategy '{name}' from builder status {current.builder_status}")
        current = await self._ensure_symbol_from_underlying(current)
        if self._runtime is not None and not self._symbol_of(current):
            # Paper Trading Readiness: deploy() used to always succeed here
            # and disclose the gap honestly via is_registered=False. Now a
            # hard failure, deliberately — an operator relying on
            # unattended paper trading needs a loud error at deploy time,
            # not a strategy that silently never sees a candle. Gated on
            # self._runtime the same way every other runtime hook in this
            # class is: with no runtime configured, there's nothing to
            # register into, so the check would be moot — in production a
            # runtime is always configured (api/dependencies/strategy.py).
            raise StrategyBuilderError(f"Cannot deploy strategy '{name}' — market_selection.symbol is required before deployment")
        options_error = self._market_selection_valid_for_options(current)
        if self._runtime is not None and options_error is not None:
            raise StrategyBuilderError(f"Cannot deploy strategy '{name}' — {options_error}")
        if current.status is not StrategyStatus.RUNNING:
            # Reuses the existing StrategyStatus transition (see class docstring) — but only
            # when actually needed. A strategy previously enabled via the plain Strategy
            # Management "Enable" toggle (a separate, older action on the same `status`
            # column) can already be RUNNING by the time it's deployed here for the first
            # time through the Builder; calling enable() again would hit _apply_transition's
            # strict "enable" set (INITIALIZING/DISABLED/PAUSED only) and raise
            # StrategyActionError for no real reason — the desired end state (RUNNING) is
            # already true, so there's nothing to transition.
            await self.enable(name)
        row = await self._persistence.update_builder_status(name, "PAPER_TRADING")
        assert row is not None
        if self._runtime is not None:
            self._runtime.register(name, definition=current.builder_definition or {}, symbol=self._symbol_of(current))
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def go_live(self, name: str) -> StrategyView:
        """
        Marks a strategy live-approved (PUBLISHED/PAPER_TRADING -> LIVE_TRADING)
        and, like deploy(), attempts runtime registration — independently
        of deploy(), since go_live() can be called directly from PUBLISHED,
        bypassing deploy() entirely (register() is idempotent, so calling
        it again for an already-registered name from deploy() is a no-op).

        Still does NOT touch the app-wide Settings.trading_mode switch —
        whether this has any real effect on live order placement depends
        entirely on that separate, existing, untouched switch, which this
        method can't see or control.
        """
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.builder_status not in _BUILDER_TRANSITIONS["go_live"]:
            raise StrategyBuilderError(f"Cannot go_live strategy '{name}' from builder status {current.builder_status}")
        current = await self._ensure_symbol_from_underlying(current)
        if self._runtime is not None and not self._symbol_of(current):
            raise StrategyBuilderError(f"Cannot go_live strategy '{name}' — market_selection.symbol is required before going live")
        options_error = self._market_selection_valid_for_options(current)
        if self._runtime is not None and options_error is not None:
            raise StrategyBuilderError(f"Cannot go_live strategy '{name}' — {options_error}")
        row = await self._persistence.update_builder_status(name, "LIVE_TRADING")
        assert row is not None
        if self._runtime is not None:
            self._runtime.register(name, definition=current.builder_definition or {}, symbol=self._symbol_of(current))
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def pause_deployment(self, name: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        await self.pause(name)  # existing StrategyStatus RUNNING -> PAUSED transition
        if current.builder_status in {"PAPER_TRADING", "LIVE_TRADING"}:
            await self._persistence.update_builder_status(name, "PAUSED")
            if self._runtime is not None:
                self._runtime.pause(name)
        refreshed = await self.get_strategy(name)
        assert refreshed is not None
        return refreshed

    async def resume_deployment(self, name: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        await self.resume(name)  # existing StrategyStatus PAUSED -> RUNNING transition
        if current.builder_status == "PAUSED":
            await self._persistence.update_builder_status(name, "PAPER_TRADING")
            if self._runtime is not None:
                self._runtime.resume(name)
        refreshed = await self.get_strategy(name)
        assert refreshed is not None
        return refreshed

    async def archive(self, name: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.status in {StrategyStatus.RUNNING, StrategyStatus.PAUSED}:
            await self.disable(name)
        row = await self._persistence.update_builder_status(name, "ARCHIVED")
        assert row is not None
        if self._runtime is not None:
            self._runtime.stop(name)
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def clone(self, name: str, new_name: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if await self._persistence.get_strategy(new_name) is not None:
            raise StrategyBuilderError(f"A strategy named '{new_name}' already exists")
        row = await self._persistence.create_strategy(
            new_name, description=current.description, category=current.category, definition=current.builder_definition or {}
        )
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def delete(self, name: str) -> None:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.builder_definition is None:
            raise StrategyBuilderError(f"'{name}' is not a builder-authored strategy and cannot be deleted here")
        if self._runtime is not None:
            self._runtime.stop(name)
        row = await self._persistence.soft_delete_strategy(name)
        assert row is not None

    async def create_version(
        self, name: str, *, change_note: str | None = None, created_by: str | None = None
    ) -> StrategyVersionView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        return await self._snapshot_version(current, change_note=change_note, created_by=created_by)

    async def list_versions(self, name: str) -> list[StrategyVersionView]:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        rows = await self._persistence.list_strategy_versions(current.id)
        return [_to_version_view(row) for row in rows]

    async def get_version(self, name: str, version: str) -> StrategyVersionView | None:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        row = await self._persistence.get_strategy_version(current.id, version)
        return _to_version_view(row) if row is not None else None

    async def restore_version(self, name: str, version: str) -> StrategyView:
        target = await self.get_version(name, version)
        if target is None:
            raise StrategyBuilderError(f"Version '{version}' not found for strategy '{name}'")
        row = await self._persistence.update_strategy_definition(name, target.definition_snapshot)
        assert row is not None
        row = await self._persistence.update_builder_status(name, "DRAFT")  # a restore is a draft edit
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def rollback_version(self, name: str, version: str) -> StrategyView:
        if await self.get_strategy(name) is None:
            raise KeyError(name)
        target = await self.get_version(name, version)
        if target is None:
            raise StrategyBuilderError(f"Version '{version}' not found for strategy '{name}'")
        row = await self._persistence.update_strategy_definition(name, target.definition_snapshot)
        assert row is not None
        # More automated than restore_version(): reverts BOTH definition
        # and builder_status to exactly what this version snapshot
        # recorded (builder_status_at_snapshot — now always accurate,
        # since publish() flips to PUBLISHED before snapshotting) rather
        # than restore_version()'s always-DRAFT "bring back the content to
        # keep editing" behavior.
        row = await self._persistence.update_builder_status(name, target.builder_status_at_snapshot)
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def _apply_builder_transition(self, name: str, action: str, target_status: str) -> StrategyView:
        current = await self.get_strategy(name)
        if current is None:
            raise KeyError(name)
        if current.builder_status not in _BUILDER_TRANSITIONS[action]:
            raise StrategyBuilderError(f"Cannot {action} strategy '{name}' from builder status {current.builder_status}")
        row = await self._persistence.update_builder_status(name, target_status)
        assert row is not None
        registered_names = set(self._manager.list_strategies())
        return _to_view(row, registered_names)

    async def _snapshot_version(
        self, current: StrategyView, *, change_note: str | None, created_by: str | None
    ) -> StrategyVersionView:
        next_version = _bump_version(current.version)
        version_row = await self._persistence.create_strategy_version(
            current.id,
            version=next_version,
            snapshot=current.builder_definition or {},
            builder_status=current.builder_status,
            change_note=change_note,
            created_by=created_by,
        )
        await self._persistence.update_strategy_metadata(current.name, version=next_version)
        return _to_version_view(version_row)
