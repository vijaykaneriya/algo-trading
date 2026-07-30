"""
services/instrument_selection_config.py

InstrumentSelectionConfig — every tunable this engine reads, built once
from Settings in the DI layer ("read from configuration, never hardcode
values").

underlying_symbol/scrip/segment are ALL configurable — that's what makes
"support NIFTY today, BANKNIFTY/FINNIFTY/SENSEX/etc. later without
modifying existing code" literally true: switching underlyings is a
config change (new Settings values / a new InstrumentSelectionConfig
instance), never a code change. Nothing in ExpiryResolver, StrikeCalculator,
OptionChainManager, or WatchlistManager references "NIFTY" anywhere.

Deliberately mutable (not frozen), same reasoning as RiskManagerConfig
(Step 11): POST /instrument/config mutates this object's fields in
place, and every service holding a reference to it (OptionChainManager,
InstrumentSelectionEngine) sees the update immediately, with no need to
rebuild the whole dependency graph.
"""

from dataclasses import dataclass


@dataclass
class InstrumentSelectionConfig:
    underlying_symbol: str          # display name, e.g. "NIFTY"
    underlying_scrip: int           # Dhan securityId for the underlying, e.g. 13
    underlying_segment: str         # Dhan segment, e.g. "IDX_I"
    option_exchange_segment: str    # segment the option CONTRACTS trade in, e.g. "NSE_FNO"

    strike_interval: float          # e.g. 50 for NIFTY
    monitor_range: int              # e.g. 3 -> ATM-3 .. ATM+3
    enable_ce: bool
    enable_pe: bool
    default_lot_size: int           # NOT returned by the option-chain API and changes over time
                                     # (NSE has revised NIFTY's lot size more than once) — must be
                                     # configured, never hardcoded or silently defaulted to 0.
    default_tick_size: float        # NSE F&O standard is 0.05; also not returned by this endpoint

    watchlist_refresh_interval_seconds: float
    spot_refresh_interval_seconds: float

    max_instruments: int
    min_premium: float
    max_premium: float

    auto_expiry_switch: bool
    auto_atm_shift: bool

    expiry_cache_ttl_seconds: float
    option_chain_cache_ttl_seconds: float
