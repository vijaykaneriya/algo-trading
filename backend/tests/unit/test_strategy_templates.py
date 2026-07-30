"""
tests/unit/test_strategy_templates.py

Covers services/strategy_templates.py's static catalog — shape, lookup,
and that every template's definition is structurally valid (reuses
StrategyRegistryService's own validate_definition(), not a duplicate
check) since these are seeded, code-authored definitions with no runtime
schema enforcement of their own until instantiated.
"""

from src.services.strategy_registry_service import validate_definition
from src.services.strategy_templates import get_template, get_templates

_EXPECTED_IDS = {"ema-trend-following", "orb", "vwap-reversal"}


class TestGetTemplates:
    def test_returns_all_three_templates(self):
        templates = get_templates()
        assert {t.id for t in templates} == _EXPECTED_IDS

    def test_returns_a_copy_not_the_live_list(self):
        templates = get_templates()
        templates.clear()
        assert len(get_templates()) == 3

    def test_every_template_definition_is_structurally_valid(self):
        for template in get_templates():
            result = validate_definition(template.definition)
            assert result.valid is True, f"{template.id}: {result.errors}"


class TestGetTemplate:
    def test_known_id_returns_the_template(self):
        template = get_template("orb")
        assert template is not None
        assert template.name == "Opening Range Breakout"
        assert template.category == "breakout"

    def test_unknown_id_returns_none(self):
        assert get_template("does-not-exist") is None
