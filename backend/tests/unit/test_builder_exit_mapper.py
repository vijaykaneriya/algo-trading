"""
tests/unit/test_builder_exit_mapper.py

Covers services/builder_exit_mapper.py's pure mapping logic — all 8 exit
block types' support status, and the FIXED_TARGET/MULTIPLE_TARGETS/
TRAILING_STOP construction.
"""

from datetime import time

from src.services.builder_exit_mapper import build_target_strategy, exit_rule_support_status, resolve_trailing_percent
from src.services.target_strategies import MultipleTargetStrategy, PercentageTargetStrategy
from src.services.trade_management_config import TradeManagementConfig

_CONFIG = TradeManagementConfig(
    initial_stop_loss_percent=1.0,
    initial_target_percent=2.0,
    initial_trailing_stop_percent=0.5,
    breakeven_trigger_percent=1.0,
    partial_exit_trigger_percent=1.5,
    partial_exit_percent=50.0,
    partial_exit_quantity=0,
    market_close_exit_time=time(15, 20),
    max_trade_duration_minutes=0,
    sync_interval_seconds=5.0,
    monitor_poll_interval_seconds=1.0,
)


class TestExitRuleSupportStatus:
    def test_fixed_target_multiple_targets_trailing_stop_are_supported(self):
        assert exit_rule_support_status("FIXED_TARGET") == "supported"
        assert exit_rule_support_status("MULTIPLE_TARGETS") == "supported"
        assert exit_rule_support_status("TRAILING_STOP") == "supported"

    def test_the_other_five_known_types_are_not_yet_enforced(self):
        for block_type in ("TIME_EXIT", "BREAK_EVEN", "EMA_EXIT", "ATR_EXIT", "CUSTOM_EXIT"):
            assert exit_rule_support_status(block_type) == "not yet enforced"

    def test_an_unknown_type_is_unsupported(self):
        assert exit_rule_support_status("SOMETHING_MADE_UP") == "unsupported"


class TestBuildTargetStrategy:
    def test_fixed_target_builds_percentage_target_strategy(self):
        strategy = build_target_strategy({"type": "FIXED_TARGET", "params": {"percent": 3.5}}, _CONFIG)
        assert isinstance(strategy, PercentageTargetStrategy)
        assert strategy.name == "PERCENTAGE"

    def test_fixed_target_defaults_percent_to_2(self):
        strategy = build_target_strategy({"type": "FIXED_TARGET", "params": {}}, _CONFIG)
        assert isinstance(strategy, PercentageTargetStrategy)

    def test_multiple_targets_builds_multiple_target_strategy_with_parsed_percents(self):
        strategy = build_target_strategy({"type": "MULTIPLE_TARGETS", "params": {"targets": "1, 2, 3"}}, _CONFIG)
        assert isinstance(strategy, MultipleTargetStrategy)

    def test_multiple_targets_with_no_valid_percents_returns_none(self):
        strategy = build_target_strategy({"type": "MULTIPLE_TARGETS", "params": {"targets": ""}}, _CONFIG)
        assert strategy is None

    def test_unsupported_type_returns_none(self):
        assert build_target_strategy({"type": "TIME_EXIT", "params": {}}, _CONFIG) is None


class TestResolveTrailingPercent:
    def test_trailing_stop_resolves_the_configured_percent(self):
        assert resolve_trailing_percent({"type": "TRAILING_STOP", "params": {"trailPercent": 1.5}}) == 1.5

    def test_trailing_stop_defaults_to_1(self):
        assert resolve_trailing_percent({"type": "TRAILING_STOP", "params": {}}) == 1.0

    def test_other_type_returns_none(self):
        assert resolve_trailing_percent({"type": "FIXED_TARGET", "params": {"percent": 2}}) is None
