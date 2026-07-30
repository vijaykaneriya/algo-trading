"""
api/v1/schemas/scanner.py

Pydantic v2 schemas for the Market Scanner API.
"""

from datetime import date, datetime

from pydantic import BaseModel

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.position import OptionType
from src.services.scanner_configuration import ScannerConfiguration


class CandidateInstrumentResponse(BaseModel):
    trading_symbol: str
    security_id: str
    strike: float
    option_type: OptionType
    expiry: date
    status: InstrumentStatus
    ltp: float | None
    volume: int | None
    bid: float | None
    ask: float | None
    oi: int | None
    liquidity_score: float
    scanner_score: float
    validation_status: ValidationStatus
    accepted_filters: list[str]
    rejected_filters: list[str]
    timestamp: datetime | None

    @classmethod
    def from_domain(cls, candidate: CandidateInstrument) -> "CandidateInstrumentResponse":
        return cls(
            trading_symbol=candidate.trading_symbol, security_id=candidate.security_id, strike=candidate.strike,
            option_type=candidate.option_type, expiry=candidate.expiry, status=candidate.status,
            ltp=candidate.ltp, volume=candidate.volume, bid=candidate.bid, ask=candidate.ask, oi=candidate.oi,
            liquidity_score=candidate.liquidity_score, scanner_score=candidate.scanner_score,
            validation_status=candidate.validation_status, accepted_filters=candidate.accepted_filters,
            rejected_filters=candidate.rejected_filters, timestamp=candidate.timestamp,
        )


class CandidatesResponse(BaseModel):
    count: int
    candidates: list[CandidateInstrumentResponse]


class ScannerRunResponse(BaseModel):
    reason: str
    total_scanned: int
    accepted: int
    rejected: int
    timestamp: datetime


class ScannerStatisticsResponse(BaseModel):
    total_runs: int
    last_run_at: datetime | None
    last_run_reason: str | None
    last_duration_ms: float
    total_scanned: int
    total_accepted: int
    total_rejected: int
    rejected_by_filter: dict[str, int]


class ScannerConfigResponse(BaseModel):
    min_premium: float
    max_premium: float
    min_volume: int
    enable_volume_filter: bool
    enable_liquidity_filter: bool
    min_liquidity_score: float
    max_spread_percent: float
    enable_spread_filter: bool
    no_movement_duration_seconds: float
    price_spike_percent: float
    max_data_age_seconds: float
    max_candidates: int
    scanner_interval_seconds: float
    score_cache_ttl_seconds: float
    weight_liquidity: float
    weight_volume: float
    weight_premium_quality: float
    weight_spread: float
    weight_price_stability: float
    weight_freshness: float
    weight_atm_proximity: float

    @classmethod
    def from_domain(cls, config: ScannerConfiguration) -> "ScannerConfigResponse":
        return cls(**config.__dict__)


class ScannerConfigUpdateRequest(BaseModel):
    """All fields optional — POST /scanner/config only changes what you send."""

    min_premium: float | None = None
    max_premium: float | None = None
    min_volume: int | None = None
    enable_volume_filter: bool | None = None
    enable_liquidity_filter: bool | None = None
    min_liquidity_score: float | None = None
    max_spread_percent: float | None = None
    enable_spread_filter: bool | None = None
    no_movement_duration_seconds: float | None = None
    price_spike_percent: float | None = None
    max_data_age_seconds: float | None = None
    max_candidates: int | None = None
    scanner_interval_seconds: float | None = None
    score_cache_ttl_seconds: float | None = None
    weight_liquidity: float | None = None
    weight_volume: float | None = None
    weight_premium_quality: float | None = None
    weight_spread: float | None = None
    weight_price_stability: float | None = None
    weight_freshness: float | None = None
    weight_atm_proximity: float | None = None
