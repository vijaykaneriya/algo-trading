"""
domain/entities/expiry_selection.py

ExpirySelectionMode — every expiry-choice a Strategy Builder strategy
can configure for its Options trades (Enterprise Instrument Selection
Framework). Same string-enum shape as StrikeSelectionMode.
"""

from enum import Enum


class ExpirySelectionMode(str, Enum):
    CURRENT_WEEKLY = "CURRENT_WEEKLY"
    NEXT_WEEKLY = "NEXT_WEEKLY"
    MONTHLY = "MONTHLY"
    CUSTOM = "CUSTOM"
