"""
api/v1/schemas/instrument.py

Pydantic v2 schemas for the Instrument Selection Engine API.
"""

from datetime import date, datetime

from pydantic import BaseModel

from src.domain.entities.index_underlying import IndexUnderlyingDefinition
from src.domain.entities.instrument_metadata import InstrumentMetadata, InstrumentStatus, SubscriptionStatus
from src.domain.entities.position import OptionType
from src.services.instrument_selection_config import InstrumentSelectionConfig


class IndexUnderlyingResponse(BaseModel):
    code: str
    display_name: str

    @classmethod
    def from_domain(cls, d: IndexUnderlyingDefinition) -> "IndexUnderlyingResponse":
        return cls(code=d.code, display_name=d.display_name)


class InstrumentMetadataResponse(BaseModel):
    exchange: str
    underlying: str
    expiry: date
    strike: float
    option_type: OptionType
    trading_symbol: str
    security_id: str
    lot_size: int
    tick_size: float
    status: InstrumentStatus
    subscription_status: SubscriptionStatus
    last_updated: datetime
    last_price: float | None

    @classmethod
    def from_domain(cls, instrument: InstrumentMetadata) -> "InstrumentMetadataResponse":
        return cls(
            exchange=instrument.exchange, underlying=instrument.underlying, expiry=instrument.expiry,
            strike=instrument.strike, option_type=instrument.option_type, trading_symbol=instrument.trading_symbol,
            security_id=instrument.security_id, lot_size=instrument.lot_size, tick_size=instrument.tick_size,
            status=instrument.status, subscription_status=instrument.subscription_status,
            last_updated=instrument.last_updated, last_price=instrument.last_price,
        )


class WatchlistResponse(BaseModel):
    underlying: str
    expiry: date | None
    atm_strike: float | None
    count: int
    instruments: list[InstrumentMetadataResponse]


class RefreshResponse(BaseModel):
    reason: str
    total: int
    added: int
    removed: int
    updated: int


class ConfigResponse(BaseModel):
    underlying_symbol: str
    underlying_scrip: int
    underlying_segment: str
    option_exchange_segment: str
    strike_interval: float
    monitor_range: int
    enable_ce: bool
    enable_pe: bool
    default_lot_size: int
    default_tick_size: float
    watchlist_refresh_interval_seconds: float
    spot_refresh_interval_seconds: float
    max_instruments: int
    min_premium: float
    max_premium: float
    auto_expiry_switch: bool
    auto_atm_shift: bool
    expiry_cache_ttl_seconds: float
    option_chain_cache_ttl_seconds: float

    @classmethod
    def from_domain(cls, config: InstrumentSelectionConfig) -> "ConfigResponse":
        return cls(**config.__dict__)


class ConfigUpdateRequest(BaseModel):
    """All fields optional — POST /instrument/config only changes what you send."""

    strike_interval: float | None = None
    monitor_range: int | None = None
    enable_ce: bool | None = None
    enable_pe: bool | None = None
    default_lot_size: int | None = None
    default_tick_size: float | None = None
    watchlist_refresh_interval_seconds: float | None = None
    spot_refresh_interval_seconds: float | None = None
    max_instruments: int | None = None
    min_premium: float | None = None
    max_premium: float | None = None
    auto_expiry_switch: bool | None = None
    auto_atm_shift: bool | None = None


class CacheStatsResponse(BaseModel):
    expiry_entries: int
    option_chain_entries: int
    expiry_fresh: int
    option_chain_fresh: int
