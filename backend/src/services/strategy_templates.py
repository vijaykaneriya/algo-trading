"""
services/strategy_templates.py

Static Strategy Template catalog — the backend counterpart of the
frontend's own services/template.service.ts (same 3 templates: same ids,
names, descriptions, categories, and rule composition), so the two agree
once a future step wires a UI up against this route instead of the
frontend's hardcoded copy.

No DB table: per this step's scope decision, templates are read-only,
seeded-in-code content, not something a user can create/edit — the same
"static Python catalog" shape the frontend already uses, not a new
persistence concept. Reuses StrategyDefinitionSchema (from
api/v1/schemas/strategy_builder.py) to build each definition instead of
duplicating its default-field shape.
"""

from dataclasses import dataclass

from src.api.v1.schemas.strategy_builder import ExitRulesSchema, RuleBlockSchema, RuleSectionSchema, StrategyDefinitionSchema


@dataclass(frozen=True, slots=True)
class StrategyTemplate:
    id: str
    name: str
    description: str
    category: str
    definition: dict


def _block(block_id: str, rule_type: str, **params) -> RuleBlockSchema:
    return RuleBlockSchema(id=block_id, type=rule_type, enabled=True, order=0, params=params)


_TEMPLATES: list[StrategyTemplate] = [
    StrategyTemplate(
        id="ema-trend-following",
        name="EMA Trend Following",
        description="Enter on a fast/slow EMA cross, exit on a fixed target with a trailing stop.",
        category="trend",
        definition=StrategyDefinitionSchema(
            entry_rules=RuleSectionSchema(operator="AND", blocks=[_block("entry-1", "EMA_CROSS", fastPeriod=9, slowPeriod=21)]),
            exit_rules=ExitRulesSchema(blocks=[_block("exit-1", "TRAILING_STOP", trailPercent=1)]),
        ).model_dump(),
    ),
    StrategyTemplate(
        id="orb",
        name="Opening Range Breakout",
        description="Enter on a price breakout confirmed by volume, exit on a fixed target.",
        category="breakout",
        definition=StrategyDefinitionSchema(
            entry_rules=RuleSectionSchema(operator="AND", blocks=[_block("entry-1", "PRICE_BREAKOUT", lookbackPeriod=20, direction="ABOVE")]),
            confirmation_rules=RuleSectionSchema(operator="AND", blocks=[_block("confirm-1", "VOLUME_CONFIRMATION", minVolume=100000)]),
            exit_rules=ExitRulesSchema(blocks=[_block("exit-1", "FIXED_TARGET", percent=2)]),
        ).model_dump(),
    ),
    StrategyTemplate(
        id="vwap-reversal",
        name="VWAP Reversal",
        description="Enter on a VWAP cross, exit at break-even once in profit.",
        category="reversal",
        definition=StrategyDefinitionSchema(
            entry_rules=RuleSectionSchema(operator="AND", blocks=[_block("entry-1", "VWAP", direction="ABOVE")]),
            exit_rules=ExitRulesSchema(blocks=[_block("exit-1", "BREAK_EVEN", triggerPercent=1)]),
        ).model_dump(),
    ),
]


def get_templates() -> list[StrategyTemplate]:
    return list(_TEMPLATES)


def get_template(template_id: str) -> StrategyTemplate | None:
    return next((t for t in _TEMPLATES if t.id == template_id), None)
