"""
api/v1/schemas/strategy_builder.py

Pydantic v2 schemas for the Strategy Builder Framework (Step S1).

`builder_definition` field names are snake_case throughout (`entry_rules`,
`market_selection`, `supported_exchanges`, ...) — matching this codebase's
established, deliberate wire-format convention (see CLAUDE.md: "Backend
wire format is snake_case... this is deliberate"), same as every other
schema in this package.

Nothing here validates rule *semantics* — `RuleBlockSchema.params` is an
open `dict`, since per-rule-type parameter shapes belong to the frontend's
static rule-catalog (`rule-catalog.constants.ts`), which the backend has
no equivalent of yet (see `strategy_registry_service.py::validate_definition`'s
own docstring for why). `risk_rules`/`position_sizing`/`trade_management`
are intentionally absent from this schema — no editor exists for them in
this step; adding empty placeholder fields for a section with no writer
would just be a fabricated capability sitting unused.

No separate "StrategyBuilderResponse" here — `api/v1/schemas/strategy.py`'s
existing `StrategyResponse` was extended (Step S1) with `builder_status`/
`builder_definition` and is reused directly by every route in
`api/v1/routes/strategy_builder.py`; a parallel response schema with
near-identical fields would have been exactly the duplication this step's
own "never duplicate existing code" instruction rules out.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.services.strategy_registry_service import StrategyValidationResult, StrategyVersionView


class RuleBlockSchema(BaseModel):
    id: str
    type: str
    enabled: bool = True
    order: int = 0
    params: dict = Field(default_factory=dict)


class RuleSectionSchema(BaseModel):
    """Entry/Confirmation rules — support an AND/OR combinator across blocks per the spec."""

    operator: Literal["AND", "OR"] = "AND"
    blocks: list[RuleBlockSchema] = Field(default_factory=list)


class ExitRulesSchema(BaseModel):
    """Exit rules have no AND/OR combinator in the spec — every configured exit rule applies independently."""

    blocks: list[RuleBlockSchema] = Field(default_factory=list)


class StrategyMetadataSchema(BaseModel):
    author: str | None = None
    tags: list[str] = Field(default_factory=list)
    supported_exchanges: list[str] = Field(default_factory=list)
    supported_products: list[str] = Field(default_factory=list)
    supported_timeframes: list[str] = Field(default_factory=list)
    paper_enabled: bool = True
    live_enabled: bool = False
    priority: int = 0


class MarketSelectionSchema(BaseModel):
    exchange: str | None = None
    segment: str | None = None
    instrument_type: str | None = None
    # Deprecated — the raw Dhan security_id path predating the Instrument
    # Selection & Option Resolution Framework. Still read (see
    # decision_monitor.py::_legacy_market_selection) for the handful of
    # strategies that only ever set this; new strategies should set
    # underlying_type/underlying/trading_instrument below instead, which
    # resolve to a real symbol automatically. Kept, not removed — this is
    # the backward-compatibility path, not dead code.
    symbol: str | None = None
    watchlist: str | None = None
    scanner_source: str | None = None
    trading_session: str | None = None
    allowed_days: list[str] = Field(default_factory=list)
    market_context: str | None = None

    # ── Instrument Selection & Option Resolution Framework ─────────
    # What a live signal actually resolves to and trades — see
    # services/instrument_resolution_service.py. underlying_type/
    # underlying/trading_instrument are required together once set;
    # option_direction/strike_selection/expiry_selection are required
    # together only when trading_instrument == "OPTIONS" (enforced at
    # deploy time, see strategy_registry_service.py's
    # _market_selection_valid_for_options()).
    underlying_type: str | None = None  # "INDEX" | "EQUITY" (EQUITY is UI-present, not yet resolvable — see that step's plan)
    underlying: str | None = None  # a code from GET /instrument/underlyings, e.g. "NIFTY_50"
    trading_instrument: str | None = None  # "UNDERLYING" | "FUTURES" | "OPTIONS"
    option_direction: str | None = None  # "SIGNAL_DECIDES" | "CALL_ONLY" | "PUT_ONLY"
    strike_selection: str | None = None  # a StrikeSelectionMode value
    strike_custom_offset: int | None = None  # only meaningful when strike_selection == "CUSTOM_OFFSET"
    expiry_selection: str | None = None  # an ExpirySelectionMode value
    expiry_custom_date: str | None = None  # ISO date, only meaningful when expiry_selection == "CUSTOM"


class StrategyDefinitionSchema(BaseModel):
    metadata: StrategyMetadataSchema = Field(default_factory=StrategyMetadataSchema)
    market_selection: MarketSelectionSchema = Field(default_factory=MarketSelectionSchema)
    entry_rules: RuleSectionSchema = Field(default_factory=RuleSectionSchema)
    confirmation_rules: RuleSectionSchema = Field(default_factory=RuleSectionSchema)
    exit_rules: ExitRulesSchema = Field(default_factory=ExitRulesSchema)


class StrategyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    category: str = "general"
    definition: StrategyDefinitionSchema = Field(default_factory=StrategyDefinitionSchema)


class StrategyDefinitionUpdateRequest(BaseModel):
    definition: StrategyDefinitionSchema


class StrategyCloneRequest(BaseModel):
    new_name: str = Field(min_length=1, max_length=100)


class StrategyVersionCreateRequest(BaseModel):
    change_note: str | None = None


class StrategyValidationResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]

    @classmethod
    def from_domain(cls, result: StrategyValidationResult) -> "StrategyValidationResponse":
        return cls(valid=result.valid, errors=result.errors, warnings=result.warnings)


class StrategyVersionResponse(BaseModel):
    id: UUID
    strategy_id: UUID
    version: str
    definition_snapshot: dict
    builder_status_at_snapshot: str
    change_note: str | None
    created_by: str | None
    created_at: datetime

    @classmethod
    def from_domain(cls, view: StrategyVersionView) -> "StrategyVersionResponse":
        return cls(
            id=view.id,
            strategy_id=view.strategy_id,
            version=view.version,
            definition_snapshot=view.definition_snapshot,
            builder_status_at_snapshot=view.builder_status_at_snapshot,
            change_note=view.change_note,
            created_by=view.created_by,
            created_at=view.created_at,
        )
