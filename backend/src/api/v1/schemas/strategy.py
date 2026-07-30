"""
api/v1/schemas/strategy.py

Pydantic v2 schemas for the Strategy Management API.

StrategySignalResponse deliberately types confidence/decision_status/
execution_status/current_state as `| None` and always sends them as
null today — the Decision Engine doesn't persist per-signal approval,
confidence, or execution outcomes yet (see StrategyRegistryService's
docstring), and fabricating values here would violate "these values come
from backend APIs, never calculated/invented." The fields exist so the
frontend contract is stable once that persistence lands.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from src.domain.entities.strategy_status import StrategyHealth, StrategyStatus
from src.infrastructure.database.models.trading import SignalModel
from src.services.strategy_registry_service import StrategyStatistics, StrategyView


class StrategyConfigResponse(BaseModel):
    priority: int
    max_positions: int
    max_trades_per_day: int
    trading_session: str
    risk_profile: str
    cooldown_seconds: int
    execution_mode: str


class StrategyConfigUpdateRequest(BaseModel):
    """All fields optional — PATCH /strategies/{name}/config only changes what you send. Ranges enforced here; StrategyRegistryService re-validates before persisting."""

    priority: int | None = Field(default=None, ge=0)
    max_positions: int | None = Field(default=None, ge=1)
    max_trades_per_day: int | None = Field(default=None, ge=1)
    trading_session: str | None = None
    risk_profile: str | None = None
    cooldown_seconds: int | None = Field(default=None, ge=0)
    execution_mode: str | None = None


class StrategyResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    category: str
    version: str
    owner: str | None
    status: StrategyStatus
    health: StrategyHealth
    is_registered: bool
    config: StrategyConfigResponse
    created_at: datetime
    updated_at: datetime
    # Strategy Builder Framework (Step S1) additions. Safe/backward-
    # compatible: the pre-existing frontend's RawStrategy type doesn't
    # declare these fields, so it silently ignores them (no runtime
    # validation on the TS side) — no new list route needed just to let
    # the new builder frontend see builder_status/builder_definition on
    # every row via this same, already-real GET /strategies.
    builder_status: str
    builder_definition: dict | None

    @classmethod
    def from_domain(cls, view: StrategyView) -> "StrategyResponse":
        return cls(
            id=view.id,
            name=view.name,
            description=view.description,
            category=view.category,
            version=view.version,
            owner=view.owner,
            status=view.status,
            health=view.health,
            is_registered=view.is_registered,
            config=StrategyConfigResponse(**view.config.to_dict()),
            created_at=view.created_at,
            updated_at=view.updated_at,
            builder_status=view.builder_status,
            builder_definition=view.builder_definition,
        )


class StrategyListResponse(BaseModel):
    count: int
    strategies: list[StrategyResponse]


class StrategyStatisticsResponse(BaseModel):
    strategy_name: str
    signals_generated: int
    approved: int | None
    rejected: int | None
    executed: int
    success_rate: float | None
    win_ratio: float | None
    avg_holding_time_seconds: float | None
    avg_profit: float | None
    avg_loss: float | None
    last_execution: datetime | None

    @classmethod
    def from_domain(cls, stats: StrategyStatistics) -> "StrategyStatisticsResponse":
        return cls(
            strategy_name=stats.strategy_name,
            signals_generated=stats.signals_generated,
            approved=stats.approved,
            rejected=stats.rejected,
            executed=stats.executed,
            success_rate=stats.success_rate,
            win_ratio=stats.win_ratio,
            avg_holding_time_seconds=stats.avg_holding_time_seconds,
            avg_profit=stats.avg_profit,
            avg_loss=stats.avg_loss,
            last_execution=stats.last_execution,
        )


class StrategySignalResponse(BaseModel):
    id: str
    timestamp: datetime
    instrument: str
    strategy_name: str
    signal_type: str
    confidence: float | None
    decision_status: str | None
    execution_status: str | None
    reason: list
    current_state: str | None

    @classmethod
    def from_model(cls, row: SignalModel) -> "StrategySignalResponse":
        return cls(
            id=str(row.id),
            timestamp=row.candle_timestamp,
            instrument=row.symbol,
            strategy_name=row.strategy_name,
            signal_type=row.signal_type,
            confidence=None,
            decision_status=None,
            execution_status=None,
            reason=row.reason,
            current_state=None,
        )
