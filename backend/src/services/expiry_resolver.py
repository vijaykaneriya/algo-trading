"""
services/expiry_resolver.py

ExpiryResolver — picks the current weekly expiry from a list of REAL,
exchange-reported expiry dates (from InstrumentProvider.get_expiry_list)
and detects rollover. Deliberately never computes an expiry itself (e.g.
"next Thursday") — NSE has changed which weekday NIFTY expires on before
and can again; hardcoding a weekday assumption is exactly the kind of
thing that silently breaks in production. This class only ever picks
from what the exchange actually reports, which is why it's reusable
as-is for BANKNIFTY/FINNIFTY/SENSEX/etc. — none of them get special-cased.
"""

from datetime import date


class ExpiryResolver:
    """Pure, stateless expiry selection logic — no I/O, no config, fully reusable across underlyings."""

    def resolve_current_expiry(self, available_expiries: list[date], as_of: date) -> date:
        """The nearest expiry on or after `as_of`. Raises if every known expiry has already passed."""
        upcoming = sorted(e for e in available_expiries if e >= as_of)
        if not upcoming:
            raise ValueError(f"No expiry available on or after {as_of.isoformat()} in {available_expiries}")
        return upcoming[0]

    def has_rolled_over(self, previous_expiry: date | None, current_expiry: date) -> bool:
        """True only when there WAS a previous expiry and it differs from the current one — not on first resolution."""
        return previous_expiry is not None and previous_expiry != current_expiry
