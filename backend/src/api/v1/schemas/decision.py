"""
api/v1/schemas/decision.py

Pydantic v2 schemas for the Decision Engine API.
"""

from datetime import date, datetime

from pydantic import BaseModel

from src.domain.entities.decision import DecisionStatus
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType
from src.services.decision_configuration import DecisionConfiguration


class DecisionEvaluateRequest(BaseModel):
    strategy_name: str
    underlying: str
    symbol: str
    signal_type: SignalType
    signal_timestamp: datetime
    reasons: list[str] = []
    strategy_confidence: float | None = None


class DecisionResultResponse(BaseModel):
    status: DecisionStatus
    instrument: str
    underlying: str
    expiry: date | None
    strike: float | None
    option_type: OptionType | None
    signal_direction: SignalType
    strategy_name: str
    decision_timestamp: datetime
    decision_reasons: list[str]
    context_score: float | None
    scanner_score: float | None
    confidence_score: float

    @classmethod
    def from_domain(cls, result: DecisionResult) -> "DecisionResultResponse":
        return cls(**{f: getattr(result, f) for f in cls.model_fields})


class DecisionHistoryResponse(BaseModel):
    count: int
    history: list[DecisionResultResponse]


class DecisionConfigResponse(BaseModel):
    min_confidence_score: float
    cooldown_seconds: float
    duplicate_window_seconds: float
    allowed_sessions: list[str]
    max_pending_decisions: int
    stale_data_max_age_seconds: float
    decision_cache_ttl_seconds: float
    history_max_size: int
    weight_strategy_confidence: float
    weight_scanner_score: float
    weight_context_score: float
    weight_data_freshness: float

    @classmethod
    def from_domain(cls, config: DecisionConfiguration) -> "DecisionConfigResponse":
        data = dict(config.__dict__)
        data["allowed_sessions"] = sorted(s.value for s in config.allowed_sessions)
        return cls(**data)


class DecisionConfigUpdateRequest(BaseModel):
    """All fields optional — POST /decision/config only changes what you send."""

    min_confidence_score: float | None = None
    cooldown_seconds: float | None = None
    duplicate_window_seconds: float | None = None
    max_pending_decisions: int | None = None
    stale_data_max_age_seconds: float | None = None
    weight_strategy_confidence: float | None = None
    weight_scanner_score: float | None = None
    weight_context_score: float | None = None
    weight_data_freshness: float | None = None
