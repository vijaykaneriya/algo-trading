"""
domain/entities/strike_selection.py

StrikeSelectionMode — every strike-choice a Strategy Builder strategy
can configure for its Options trades (Enterprise Instrument Selection
Framework). A plain string enum, same shape as OptionType
(domain/entities/position.py) — one source of truth for the value set
across the Pydantic schema, persisted market_selection JSON, and
StrikeSelector's own dispatch.
"""

from enum import Enum


class StrikeSelectionMode(str, Enum):
    ATM = "ATM"
    ATM_PLUS_1 = "ATM_PLUS_1"
    ATM_PLUS_2 = "ATM_PLUS_2"
    ATM_PLUS_3 = "ATM_PLUS_3"
    ATM_MINUS_1 = "ATM_MINUS_1"
    ATM_MINUS_2 = "ATM_MINUS_2"
    ATM_MINUS_3 = "ATM_MINUS_3"
    ITM = "ITM"
    DEEP_ITM = "DEEP_ITM"
    OTM = "OTM"
    DEEP_OTM = "DEEP_OTM"
    CUSTOM_OFFSET = "CUSTOM_OFFSET"
