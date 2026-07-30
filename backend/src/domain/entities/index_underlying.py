"""
domain/entities/index_underlying.py

IndexUnderlyingDefinition — one supported index underlying's real Dhan
identity (scrip id, segment, strike interval), the same three facts
Settings already hardcodes for NIFTY alone (instrument_underlying_scrip/
_segment/_strike_interval, core/config.py) generalized into a catalog
entry so InstrumentResolutionService can resolve any of the 6 supported
indices, not just NIFTY.

Values are verified against the live Dhan /optionchain/expirylist and
/optionchain endpoints (see scripts/verify_index_scrips.py), not sourced
from memory — a wrong scrip id here silently resolves nothing (Dhan
rejects an unknown/mismatched scrip), so correctness matters more than
convenience.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IndexUnderlyingDefinition:
    code: str  # stable identifier used in market_selection.underlying, e.g. "NIFTY_50"
    display_name: str  # UI label, e.g. "NIFTY 50"
    dhan_scrip: int  # Dhan's UnderlyingScrip for /optionchain and /optionchain/expirylist
    dhan_segment: str  # Dhan's UnderlyingSeg, e.g. "IDX_I"
    strike_interval: float  # real, verified strike spacing near the money
    option_exchange_segment: str  # segment the option CONTRACTS trade in — NSE_FNO for NSE indices, BSE_FNO for BSE ones (SENSEX/BANKEX)
