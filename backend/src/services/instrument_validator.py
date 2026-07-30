"""
services/instrument_validator.py

InstrumentValidator — every contract OptionChainManager builds passes
through here before it's allowed into a watchlist. Pure, stateless
(dedup state is passed in per-call, not held internally) so it can be
reused across separate build passes without carrying stale state between
expiries/refreshes.
"""

from datetime import date

from src.domain.entities.instrument_metadata import InstrumentMetadata, InstrumentStatus


class InstrumentValidator:
    def validate(self, instrument: InstrumentMetadata, expected_expiry: date, seen_keys: set[str]) -> str | None:
        """Returns a human-readable rejection reason, or None if the instrument is valid."""
        if not instrument.trading_symbol:
            return "Missing trading symbol"
        if not instrument.security_id:
            return "Missing security ID"
        if instrument.status is not InstrumentStatus.ACTIVE:
            return f"Contract not active (status={instrument.status.value})"
        if instrument.expiry != expected_expiry:
            return f"Expiry mismatch: expected {expected_expiry.isoformat()}, got {instrument.expiry.isoformat()}"
        if instrument.strike <= 0:
            return f"Invalid strike: {instrument.strike}"
        if instrument.key in seen_keys:
            return "Duplicate contract"
        return None
