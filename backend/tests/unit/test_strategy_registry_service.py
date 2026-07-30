"""
tests/unit/test_strategy_registry_service.py

Covers StrategyRegistryService — the reconciliation between StrategyManager's
in-process registration and the persisted `strategies` table, the
enable/disable/pause/resume status machine, health computation, and
config validation.
"""

from datetime import UTC, datetime

import pytest

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import Signal, SignalType
from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.strategy_status import StrategyHealth, StrategyStatus
from src.domain.entities.timeframe import Timeframe
from src.domain.interfaces.strategy import Strategy
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.indicator_service import IndicatorService
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.persistence_service import PersistenceService
from src.services.signal_engine import SignalEngine
from src.services.strategy_manager import StrategyManager
from src.services.strategy_registry_service import (
    StrategyActionError,
    StrategyBuilderError,
    StrategyConfigError,
    StrategyRegistryService,
    validate_definition,
)


class _AlwaysHold(Strategy):
    def __init__(self, name: str) -> None:
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def initialize(self) -> None:
        pass

    def on_new_candle(self, candle: Candle) -> Signal:
        return Signal(
            signal_type=SignalType.HOLD,
            symbol="NIFTY",
            timeframe=CandleInterval.ONE_MINUTE,
            timestamp=candle.timestamp,
            reason=["always hold"],
        )

    def reset(self) -> None:
        pass


_DEFAULT_CONFIG = StrategyConfig(
    priority=0, max_positions=1, max_trades_per_day=5, trading_session="ANY", risk_profile="STANDARD",
    cooldown_seconds=300, execution_mode="PAPER",
)


@pytest.fixture
def registry(session_factory) -> StrategyRegistryService:
    manager = StrategyManager()
    manager.register(_AlwaysHold("Alpha"))
    persistence = PersistenceService(session_factory)
    return StrategyRegistryService(manager, persistence, _DEFAULT_CONFIG)


@pytest.fixture
def registry_with_runtime(session_factory) -> tuple[StrategyRegistryService, LiveStrategyRuntime, StrategyManager]:
    manager = StrategyManager()
    runtime = LiveStrategyRuntime(manager, IndicatorService(), SignalEngine(), timeframe=Timeframe.FIVE_MINUTE)
    persistence = PersistenceService(session_factory)
    registry = StrategyRegistryService(manager, persistence, _DEFAULT_CONFIG, runtime=runtime)
    return registry, runtime, manager


@pytest.fixture
def registry_with_underlyings(session_factory) -> tuple[StrategyRegistryService, LiveStrategyRuntime, StrategyManager]:
    """Instrument Selection & Option Resolution Framework — adds underlying_registry=,
    exercising _ensure_symbol_from_underlying(). registry_with_runtime above deliberately
    doesn't have this, so its existing tests keep proving the auto-fill is a no-op when
    unconfigured (same optional-collaborator backward compatibility as `runtime` itself)."""
    manager = StrategyManager()
    runtime = LiveStrategyRuntime(manager, IndicatorService(), SignalEngine(), timeframe=Timeframe.FIVE_MINUTE)
    persistence = PersistenceService(session_factory)
    registry = StrategyRegistryService(manager, persistence, _DEFAULT_CONFIG, runtime=runtime, underlying_registry=IndexUnderlyingRegistry())
    return registry, runtime, manager


class TestListAndReconcile:
    async def test_registered_strategy_gets_a_db_row_with_default_config(self, registry: StrategyRegistryService):
        views = await registry.list_strategies()

        assert len(views) == 1
        assert views[0].name == "Alpha"
        assert views[0].status == StrategyStatus.INITIALIZING
        assert views[0].is_registered is True
        assert views[0].config.max_positions == 1

    async def test_unknown_strategy_returns_none(self, registry: StrategyRegistryService):
        assert await registry.get_strategy("DoesNotExist") is None


class TestHealthComputation:
    async def test_initializing_and_registered_is_healthy(self, registry: StrategyRegistryService):
        view = await registry.get_strategy("Alpha")
        assert view.health == StrategyHealth.HEALTHY

    async def test_disabled_is_offline(self, registry: StrategyRegistryService):
        await registry.enable("Alpha")
        view = await registry.disable("Alpha")
        assert view.status == StrategyStatus.DISABLED
        assert view.health == StrategyHealth.OFFLINE

    async def test_paused_is_warning(self, registry: StrategyRegistryService):
        await registry.enable("Alpha")
        view = await registry.pause("Alpha")
        assert view.status == StrategyStatus.PAUSED
        assert view.health == StrategyHealth.WARNING

    async def test_running_but_not_registered_in_process_is_error(self, session_factory):
        """A DB row can say RUNNING while no in-process Strategy instance backs it — a real gap, reported honestly."""
        manager = StrategyManager()  # nothing registered
        persistence = PersistenceService(session_factory)
        await persistence.get_or_create_strategy("Ghost", default_config=_DEFAULT_CONFIG.to_dict())
        await persistence.update_strategy_status("Ghost", StrategyStatus.RUNNING.value)

        registry = StrategyRegistryService(manager, persistence, _DEFAULT_CONFIG)
        view = await registry.get_strategy("Ghost")

        assert view.is_registered is False
        assert view.health == StrategyHealth.ERROR


class TestStatusTransitions:
    async def test_enable_moves_initializing_to_running(self, registry: StrategyRegistryService):
        view = await registry.enable("Alpha")
        assert view.status == StrategyStatus.RUNNING

    async def test_resume_requires_paused(self, registry: StrategyRegistryService):
        await registry.enable("Alpha")
        with pytest.raises(StrategyActionError):
            await registry.resume("Alpha")

    async def test_pause_requires_running(self, registry: StrategyRegistryService):
        with pytest.raises(StrategyActionError):
            await registry.pause("Alpha")

    async def test_full_lifecycle(self, registry: StrategyRegistryService):
        assert (await registry.enable("Alpha")).status == StrategyStatus.RUNNING
        assert (await registry.pause("Alpha")).status == StrategyStatus.PAUSED
        assert (await registry.resume("Alpha")).status == StrategyStatus.RUNNING
        assert (await registry.disable("Alpha")).status == StrategyStatus.DISABLED

    async def test_action_on_unknown_strategy_raises_key_error(self, registry: StrategyRegistryService):
        with pytest.raises(KeyError):
            await registry.enable("Nope")


class TestConfigUpdate:
    async def test_partial_update_merges_over_existing_config(self, registry: StrategyRegistryService):
        view = await registry.update_config("Alpha", {"priority": 5})
        assert view.config.priority == 5
        assert view.config.max_positions == 1  # untouched field keeps its value

    async def test_invalid_max_positions_rejected(self, registry: StrategyRegistryService):
        with pytest.raises(StrategyConfigError):
            await registry.update_config("Alpha", {"max_positions": 0})

    async def test_negative_cooldown_rejected(self, registry: StrategyRegistryService):
        with pytest.raises(StrategyConfigError):
            await registry.update_config("Alpha", {"cooldown_seconds": -1})


class TestStatistics:
    async def test_statistics_with_no_history_is_all_zero_or_none(self, registry: StrategyRegistryService):
        stats = await registry.get_statistics("Alpha")
        assert stats.signals_generated == 0
        assert stats.executed == 0
        assert stats.win_ratio is None
        assert stats.approved is None
        assert stats.rejected is None


# --- Strategy Builder Framework (Step S1) ----------------------------------


def _block(rule_type: str = "EMA_CROSS", **params) -> dict:
    return {"id": rule_type.lower(), "type": rule_type, "enabled": True, "order": 0, "params": params}


def _definition(*, with_entry: bool = True, with_exit: bool = True, symbol: str | None = None) -> dict:
    return {
        "metadata": {"author": "tester", "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {"exchange": "NSE", "segment": None, "instrument_type": None, "symbol": symbol, "watchlist": None,
                              "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None},
        "entry_rules": {"operator": "AND", "blocks": [_block("EMA_CROSS", fast=9, slow=21)] if with_entry else []},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": [_block("FIXED_TARGET", percent=2)] if with_exit else []},
    }


def _options_definition(symbol: str = "13", **market_selection_extra) -> dict:
    """A fully-valid Instrument Selection & Option Resolution Framework strategy — real
    structured fields, interpreter-compatible entry rule, matching _vwap_definition()'s own
    reasoning for using real param key names."""
    market_selection = {
        "exchange": "NSE", "segment": None, "instrument_type": None, "symbol": symbol, "watchlist": None,
        "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None,
        "underlying_type": "INDEX", "underlying": "NIFTY_50", "trading_instrument": "OPTIONS",
        "option_direction": "SIGNAL_DECIDES", "strike_selection": "ATM", "expiry_selection": "CURRENT_WEEKLY",
    }
    market_selection.update(market_selection_extra)
    return {
        "metadata": {"author": "tester", "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": market_selection,
        "entry_rules": {"operator": "AND", "blocks": [_block("EMA_CROSS", fast=9, slow=21)]},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": [_block("FIXED_TARGET", percent=2)]},
    }


def _vwap_definition(symbol: str) -> dict:
    """Interpreter-compatible (real param key names) — for tests that need the registered evaluator to actually evaluate, not just satisfy validate_definition()'s structural checks."""
    return {
        "metadata": {"author": "tester", "tags": [], "supported_exchanges": [], "supported_products": [],
                     "supported_timeframes": [], "paper_enabled": True, "live_enabled": False, "priority": 0},
        "market_selection": {"exchange": "NSE", "segment": None, "instrument_type": None, "symbol": symbol, "watchlist": None,
                              "scanner_source": None, "trading_session": None, "allowed_days": [], "market_context": None},
        "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "enabled": True, "order": 0, "params": {"direction": "ABOVE"}}]},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": [_block("FIXED_TARGET", percent=2)]},
    }


class TestValidateDefinitionPure:
    """validate_definition() is a pure function — no service/DB needed."""

    def test_valid_definition_has_no_errors(self):
        result = validate_definition(_definition())
        assert result.valid is True
        assert result.errors == []

    def test_missing_entry_rule_is_an_error(self):
        result = validate_definition(_definition(with_entry=False))
        assert result.valid is False
        assert any("Entry Rule" in e for e in result.errors)

    def test_missing_exit_rule_is_an_error(self):
        result = validate_definition(_definition(with_exit=False))
        assert result.valid is False
        assert any("Exit Rule" in e for e in result.errors)

    def test_block_missing_type_is_an_error(self):
        definition = _definition()
        definition["entry_rules"]["blocks"].append({"id": "x", "type": "", "enabled": True, "order": 1, "params": {}})
        result = validate_definition(definition)
        assert result.valid is False

    def test_duplicate_blocks_are_a_warning_not_an_error(self):
        definition = _definition()
        definition["entry_rules"]["blocks"].append(_block("EMA_CROSS", fast=9, slow=21))
        result = validate_definition(definition)
        assert result.valid is True  # duplicates don't block validity
        assert any("Duplicate" in w for w in result.warnings)

    def test_empty_definition_has_both_missing_rule_errors(self):
        result = validate_definition({})
        assert result.valid is False
        assert len(result.errors) == 2


class TestCreateStrategy:
    async def test_creates_a_draft_with_the_given_definition(self, registry: StrategyRegistryService):
        view = await registry.create_strategy("MyStrategy", description="test", category="trend", definition=_definition())
        assert view.builder_status == "DRAFT"
        assert view.builder_definition["entry_rules"]["blocks"][0]["type"] == "EMA_CROSS"

    async def test_duplicate_name_rejected(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        with pytest.raises(StrategyBuilderError):
            await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())

    async def test_does_not_touch_the_existing_registered_strategys_config(self, registry: StrategyRegistryService):
        """The single most important regression: builder writes never touch `config`."""
        before = await registry.get_strategy("Alpha")
        await registry.update_config("Alpha", {"priority": 7})  # simulate the existing Configuration tab being used
        await registry.create_strategy("BuilderOne", description=None, category="general", definition=_definition())
        after = await registry.get_strategy("Alpha")
        assert after.config.priority == 7
        assert before.builder_definition is None
        assert after.builder_definition is None  # Alpha was never builder-authored


class TestUpdateDefinition:
    async def test_saving_a_new_definition_reverts_validated_status_to_draft(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        await registry.validate("MyStrategy")
        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "VALIDATED"

        updated = await registry.update_definition("MyStrategy", _definition(with_exit=False))
        assert updated.builder_status == "DRAFT"

    async def test_unknown_strategy_raises_key_error(self, registry: StrategyRegistryService):
        with pytest.raises(KeyError):
            await registry.update_definition("Nope", _definition())


class TestValidateAction:
    async def test_valid_definition_sets_builder_status_validated(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        result = await registry.validate("MyStrategy")
        assert result.valid is True
        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "VALIDATED"

    async def test_invalid_definition_leaves_builder_status_as_draft(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition(with_exit=False))
        result = await registry.validate("MyStrategy")
        assert result.valid is False
        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "DRAFT"


class TestPublishDeployArchive:
    async def _ready_strategy(self, registry: StrategyRegistryService, name: str = "MyStrategy") -> None:
        await registry.create_strategy(name, description=None, category="general", definition=_definition())
        await registry.validate(name)

    async def test_publish_requires_validated_or_ready(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        with pytest.raises(StrategyBuilderError):
            await registry.publish("MyStrategy")  # still DRAFT

    async def test_publish_creates_a_version_and_bumps_version_string(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        view = await registry.publish("MyStrategy")
        assert view.builder_status == "PUBLISHED"
        assert view.version == "1.1.0"
        versions = await registry.list_versions("MyStrategy")
        assert len(versions) == 1
        assert versions[0].version == "1.1.0"

    async def test_deploy_requires_published(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        with pytest.raises(StrategyBuilderError):
            await registry.deploy("MyStrategy")  # only VALIDATED, not PUBLISHED

    async def test_deploy_reuses_enable_and_reports_honest_not_registered(self, registry: StrategyRegistryService):
        """A builder-authored strategy is never in StrategyManager — deploy must not lie about is_registered."""
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        view = await registry.deploy("MyStrategy")
        assert view.builder_status == "PAPER_TRADING"
        assert view.status == StrategyStatus.RUNNING  # existing enable() transition reused
        assert view.is_registered is False
        assert view.health == StrategyHealth.ERROR  # honest: declared RUNNING but no live instance

    async def test_go_live_requires_published_or_paper_trading(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        with pytest.raises(StrategyBuilderError):
            await registry.go_live("MyStrategy")  # still VALIDATED

    async def test_go_live_from_published(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        view = await registry.go_live("MyStrategy")
        assert view.builder_status == "LIVE_TRADING"

    async def test_go_live_from_paper_trading(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        await registry.deploy("MyStrategy")
        view = await registry.go_live("MyStrategy")
        assert view.builder_status == "LIVE_TRADING"

    async def test_go_live_does_not_touch_status_or_registration(self, registry: StrategyRegistryService):
        """go_live() is a DB-only marker — it must not silently make is_registered lie, same discipline as deploy()."""
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        before = await registry.get_strategy("MyStrategy")
        view = await registry.go_live("MyStrategy")
        assert view.status == before.status  # unchanged — go_live() never calls enable()
        assert view.is_registered is False

    async def test_pause_deployment_from_live_trading_syncs_builder_status(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        await registry.deploy("MyStrategy")
        await registry.go_live("MyStrategy")

        paused = await registry.pause_deployment("MyStrategy")
        assert paused.status == StrategyStatus.PAUSED
        assert paused.builder_status == "PAUSED"

    async def test_pause_and_resume_deployment_keep_builder_status_in_sync(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        await registry.deploy("MyStrategy")

        paused = await registry.pause_deployment("MyStrategy")
        assert paused.status == StrategyStatus.PAUSED
        assert paused.builder_status == "PAUSED"

        resumed = await registry.resume_deployment("MyStrategy")
        assert resumed.status == StrategyStatus.RUNNING
        assert resumed.builder_status == "PAPER_TRADING"

    async def test_pause_deployment_on_non_builder_strategy_is_backward_compatible(self, registry: StrategyRegistryService):
        """Alpha (pre-registered, not builder-authored) must behave exactly as before this step."""
        await registry.enable("Alpha")
        view = await registry.pause_deployment("Alpha")
        assert view.status == StrategyStatus.PAUSED
        assert view.builder_status == "DRAFT"  # untouched no-op, never left DRAFT

    async def test_archive_disables_a_running_strategy(self, registry: StrategyRegistryService):
        await self._ready_strategy(registry)
        await registry.publish("MyStrategy")
        await registry.deploy("MyStrategy")

        view = await registry.archive("MyStrategy")
        assert view.builder_status == "ARCHIVED"
        assert view.status == StrategyStatus.DISABLED


class TestCloneAndDelete:
    async def test_clone_copies_definition_into_a_fresh_draft(self, registry: StrategyRegistryService):
        await registry.create_strategy("Source", description="orig", category="trend", definition=_definition())
        clone = await registry.clone("Source", "SourceCopy")
        assert clone.builder_status == "DRAFT"
        assert clone.version == "1.0.0"
        assert clone.builder_definition["entry_rules"]["blocks"][0]["type"] == "EMA_CROSS"

    async def test_clone_rejects_name_collision(self, registry: StrategyRegistryService):
        await registry.create_strategy("Source", description=None, category="general", definition=_definition())
        with pytest.raises(StrategyBuilderError):
            await registry.clone("Source", "Alpha")  # Alpha already exists

    async def test_delete_rejects_non_builder_strategy(self, registry: StrategyRegistryService):
        with pytest.raises(StrategyBuilderError):
            await registry.delete("Alpha")

    async def test_delete_soft_deletes_a_builder_strategy(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        await registry.delete("MyStrategy")
        views = await registry.list_strategies()
        assert "MyStrategy" not in [v.name for v in views]


class TestVersioning:
    async def test_create_version_does_not_change_builder_status(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        version = await registry.create_version("MyStrategy", change_note="checkpoint")
        assert version.version == "1.1.0"
        assert version.change_note == "checkpoint"
        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "DRAFT"  # create_version alone doesn't publish

    async def test_restore_version_reverts_definition_and_sets_draft(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        await registry.validate("MyStrategy")
        await registry.publish("MyStrategy")  # v1.1.0, published, has an exit rule

        await registry.update_definition("MyStrategy", _definition(with_exit=False))  # reverts to DRAFT, exit rule gone

        restored = await registry.restore_version("MyStrategy", "1.1.0")
        assert restored.builder_status == "DRAFT"
        assert len(restored.builder_definition["exit_rules"]["blocks"]) == 1

    async def test_rollback_version_keeps_published_status(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        await registry.validate("MyStrategy")
        await registry.publish("MyStrategy")  # PUBLISHED, v1.1.0

        await registry.update_definition("MyStrategy", _definition(with_exit=False))  # DRAFT now

        rolled_back = await registry.rollback_version("MyStrategy", "1.1.0")
        assert rolled_back.builder_status == "PUBLISHED"  # unlike restore, stays published
        assert len(rolled_back.builder_definition["exit_rules"]["blocks"]) == 1

    async def test_restore_unknown_version_raises_builder_error(self, registry: StrategyRegistryService):
        await registry.create_strategy("MyStrategy", description=None, category="general", definition=_definition())
        with pytest.raises(StrategyBuilderError):
            await registry.restore_version("MyStrategy", "9.9.9")


class TestRuntimeIntegration:
    """Covers the Live Strategy Runtime hook-in — deploy()/go_live()/pause_deployment()/
    resume_deployment()/archive()/delete() calling into an optional LiveStrategyRuntime."""

    async def _ready(self, registry: StrategyRegistryService, name: str, definition: dict) -> None:
        await registry.create_strategy(name, description=None, category="general", definition=definition)
        await registry.validate(name)
        await registry.publish(name)

    async def test_deploy_with_symbol_registers_into_the_runtime(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))

        view = await registry.deploy("MyStrategy")

        assert view.is_registered is True
        assert "MyStrategy" in manager.list_strategies()
        assert runtime.find("MyStrategy") is not None
        assert runtime.find("MyStrategy").symbol == "NIFTY"

    async def test_deploy_without_symbol_is_rejected(self, registry_with_runtime):
        """Paper Trading Readiness: deploy() now hard-fails without a symbol, rather than silently
        succeeding with is_registered=False — see strategy_registry_service.py::deploy()'s own comment."""
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _definition(symbol=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.symbol"):
            await registry.deploy("MyStrategy")

        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "PUBLISHED"  # unchanged — the rejected transition never took effect
        assert view.is_registered is False
        assert runtime.find("MyStrategy") is None

    async def test_go_live_without_symbol_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _definition(symbol=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.symbol"):
            await registry.go_live("MyStrategy")

        view = await registry.get_strategy("MyStrategy")
        assert view.builder_status == "PUBLISHED"

    async def test_go_live_directly_from_published_also_registers(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))

        view = await registry.go_live("MyStrategy")  # bypasses deploy() entirely

        assert view.builder_status == "LIVE_TRADING"
        assert view.is_registered is True
        assert "MyStrategy" in manager.list_strategies()


class TestOptionsMarketSelectionValidation:
    """Instrument Selection & Option Resolution Framework — an additive check alongside
    the symbol-required one above: a strategy that opts into trading_instrument=OPTIONS must
    have its strike/expiry/direction selection fully configured before it can deploy, so a gap
    surfaces here rather than as a silent resolution failure at signal time."""

    async def _ready(self, registry: StrategyRegistryService, name: str, definition: dict) -> None:
        await registry.create_strategy(name, description=None, category="general", definition=definition)
        await registry.validate(name)
        await registry.publish(name)

    async def test_deploy_with_full_options_config_succeeds(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition())

        view = await registry.deploy("MyStrategy")

        assert view.is_registered is True
        assert view.builder_status == "PAPER_TRADING"

    async def test_deploy_options_without_option_direction_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(option_direction=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.option_direction"):
            await registry.deploy("MyStrategy")

    async def test_deploy_options_without_strike_selection_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(strike_selection=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.strike_selection"):
            await registry.deploy("MyStrategy")

    async def test_deploy_options_without_expiry_selection_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(expiry_selection=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.expiry_selection"):
            await registry.deploy("MyStrategy")

    async def test_deploy_custom_offset_without_a_value_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(strike_selection="CUSTOM_OFFSET"))

        with pytest.raises(StrategyBuilderError, match="strike_custom_offset"):
            await registry.deploy("MyStrategy")

    async def test_deploy_custom_offset_with_a_value_succeeds(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(strike_selection="CUSTOM_OFFSET", strike_custom_offset=3))

        view = await registry.deploy("MyStrategy")
        assert view.is_registered is True

    async def test_deploy_custom_expiry_without_a_value_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(expiry_selection="CUSTOM"))

        with pytest.raises(StrategyBuilderError, match="expiry_custom_date"):
            await registry.deploy("MyStrategy")

    async def test_deploy_underlying_trading_instrument_does_not_require_option_fields(self, registry_with_runtime):
        """trading_instrument=UNDERLYING never touches strike/expiry/direction selection —
        those genuinely don't apply, so the check must not fire for it."""
        registry, runtime, manager = registry_with_runtime
        definition = _options_definition(trading_instrument="UNDERLYING", option_direction=None, strike_selection=None, expiry_selection=None)
        await self._ready(registry, "MyStrategy", definition)

        view = await registry.deploy("MyStrategy")
        assert view.is_registered is True

    async def test_go_live_options_without_strike_selection_is_rejected(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(strike_selection=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.strike_selection"):
            await registry.go_live("MyStrategy")


class TestSymbolAutoFillFromUnderlying:
    """The frontend never knows a raw Dhan security_id by design — deploy()/go_live() must
    derive market_selection.symbol from `underlying` themselves before the symbol-required
    check runs, or a strategy built entirely through the new dropdowns could never deploy."""

    async def _ready(self, registry: StrategyRegistryService, name: str, definition: dict) -> None:
        await registry.create_strategy(name, description=None, category="general", definition=definition)
        await registry.validate(name)
        await registry.publish(name)

    async def test_deploy_derives_symbol_from_the_chosen_underlying(self, registry_with_underlyings):
        registry, runtime, manager = registry_with_underlyings
        await self._ready(registry, "MyStrategy", _options_definition(symbol=None, underlying="NIFTY_50"))

        view = await registry.deploy("MyStrategy")

        assert view.is_registered is True
        refreshed = await registry.get_strategy("MyStrategy")
        assert refreshed.builder_definition["market_selection"]["symbol"] == "13"  # NIFTY_50's real, verified Dhan scrip

    async def test_deploy_never_overrides_an_explicit_symbol(self, registry_with_underlyings):
        registry, runtime, manager = registry_with_underlyings
        await self._ready(registry, "MyStrategy", _options_definition(symbol="999", underlying="NIFTY_50"))

        await registry.deploy("MyStrategy")

        refreshed = await registry.get_strategy("MyStrategy")
        assert refreshed.builder_definition["market_selection"]["symbol"] == "999"

    async def test_deploy_with_neither_symbol_nor_underlying_still_fails_the_original_check(self, registry_with_underlyings):
        registry, runtime, manager = registry_with_underlyings
        await self._ready(registry, "MyStrategy", _definition(symbol=None))

        with pytest.raises(StrategyBuilderError, match="market_selection.symbol"):
            await registry.deploy("MyStrategy")

    async def test_no_underlying_registry_configured_leaves_symbol_untouched(self, registry_with_runtime):
        """Optional collaborator, same shape as every other one — a caller that doesn't pass
        underlying_registry= gets today's exact pre-framework behavior (still hard-fails
        without an explicit symbol, no auto-fill attempted)."""
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _options_definition(symbol=None, underlying="NIFTY_50"))

        with pytest.raises(StrategyBuilderError, match="market_selection.symbol"):
            await registry.deploy("MyStrategy")

    async def test_pause_then_resume_keeps_the_same_evaluator_instance_registered(self, registry_with_runtime):
        """Regression guard: re-registering on pause/resume would silently wipe BuilderStrategyEvaluator's candle-history warm-up."""
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))
        await registry.deploy("MyStrategy")

        original_evaluator = runtime._registrations["MyStrategy"].evaluator  # noqa: SLF001
        candle = Candle(timestamp=datetime(2026, 1, 1, tzinfo=UTC), open=100, high=100, low=100, close=100, volume=100)
        original_evaluator.on_new_candle(candle)  # some real warm-up progress

        paused = await registry.pause_deployment("MyStrategy")
        assert paused.builder_status == "PAUSED"
        assert "MyStrategy" in manager.list_strategies()  # still registered — not removed
        assert runtime.find("MyStrategy").state.value == "PAUSED"

        resumed = await registry.resume_deployment("MyStrategy")
        assert resumed.builder_status == "PAPER_TRADING"
        assert runtime._registrations["MyStrategy"].evaluator is original_evaluator  # noqa: SLF001 — same instance, warm-up preserved

    async def test_archive_stops_the_runtime_registration(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))
        await registry.deploy("MyStrategy")

        await registry.archive("MyStrategy")

        assert "MyStrategy" not in manager.list_strategies()
        assert runtime.find("MyStrategy") is None

    async def test_delete_stops_the_runtime_registration(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))
        await registry.deploy("MyStrategy")

        await registry.delete("MyStrategy")

        assert "MyStrategy" not in manager.list_strategies()
        assert runtime.find("MyStrategy") is None

    async def test_runtime_hooks_are_a_no_op_when_no_runtime_is_configured(self, registry: StrategyRegistryService):
        """The plain `registry` fixture (no runtime=) must behave exactly as it did before this step."""
        await self._ready(registry, "MyStrategy", _vwap_definition("NIFTY"))
        view = await registry.deploy("MyStrategy")
        assert view.builder_status == "PAPER_TRADING"
        assert view.is_registered is False  # no runtime configured — same honest-disclosure behavior as always


class TestRecoverDeployedStrategies:
    async def test_only_paper_trading_and_live_trading_strategies_recover(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await registry.create_strategy("Draft", description=None, category="general", definition=_vwap_definition("NIFTY"))  # stays DRAFT

        await registry.create_strategy("Paper", description=None, category="general", definition=_vwap_definition("BANKNIFTY"))
        await registry.validate("Paper")
        await registry.publish("Paper")
        await registry.deploy("Paper")
        runtime.stop("Paper")  # simulate a process restart — the in-memory runtime is gone, the DB row still says PAPER_TRADING

        await registry.create_strategy("Live", description=None, category="general", definition=_vwap_definition("SENSEX"))
        await registry.validate("Live")
        await registry.publish("Live")
        await registry.go_live("Live")
        runtime.stop("Live")

        summary = await registry.recover_deployed_strategies()

        assert summary == {"registered": 2, "skipped": 0}
        assert set(manager.list_strategies()) == {"Paper", "Live"}
        assert "Draft" not in manager.list_strategies()

    async def test_recovery_emits_recovered_not_registered(self, registry_with_runtime):
        registry, runtime, manager = registry_with_runtime
        await registry.create_strategy("Paper", description=None, category="general", definition=_vwap_definition("NIFTY"))
        await registry.validate("Paper")
        await registry.publish("Paper")
        await registry.deploy("Paper")
        runtime.stop("Paper")

        events = []
        runtime.on_event(events.append)

        await registry.recover_deployed_strategies()

        assert [e.event_type.value for e in events] == ["STRATEGY_RECOVERED"]

    async def test_a_strategy_missing_its_symbol_is_skipped_without_aborting_the_rest(self, registry_with_runtime):
        """Deploy itself now rejects a missing symbol outright (see TestRuntimeIntegration's own
        rejection tests), so this exercises the defense-in-depth case instead: a symbol removed
        via update_definition() *after* a strategy is already PAPER_TRADING — update_definition()
        doesn't revert builder_status for PAPER_TRADING/LIVE_TRADING rows, so this DB state is
        real and reachable, just not through deploy() directly anymore."""
        registry, runtime, manager = registry_with_runtime
        await registry.create_strategy("NoSymbol", description=None, category="general", definition=_vwap_definition("NIFTY"))
        await registry.validate("NoSymbol")
        await registry.publish("NoSymbol")
        await registry.deploy("NoSymbol")
        await registry.update_definition("NoSymbol", _definition(symbol=None))  # symbol removed post-deploy; still PAPER_TRADING
        runtime.stop("NoSymbol")  # simulate a process restart — in-memory runtime state gone

        await registry.create_strategy("HasSymbol", description=None, category="general", definition=_vwap_definition("NIFTY"))
        await registry.validate("HasSymbol")
        await registry.publish("HasSymbol")
        await registry.deploy("HasSymbol")
        runtime.stop("HasSymbol")

        summary = await registry.recover_deployed_strategies()

        assert summary == {"registered": 1, "skipped": 1}
        assert manager.list_strategies() == ["HasSymbol"]

    async def test_no_runtime_configured_returns_zero_zero(self, registry: StrategyRegistryService):
        summary = await registry.recover_deployed_strategies()
        assert summary == {"registered": 0, "skipped": 0}
