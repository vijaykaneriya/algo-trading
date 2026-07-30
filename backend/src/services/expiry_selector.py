"""
services/expiry_selector.py

ExpirySelector — turns an ExpirySelectionMode into a real expiry date,
chosen only from what the exchange actually reports (never computed,
e.g. "next Thursday") — same philosophy as ExpiryResolver
(services/expiry_resolver.py), which this reuses directly for the
CURRENT_WEEKLY case rather than re-implementing it.

MONTHLY is defined as the last expiry the exchange reports within the
nearest calendar month that still has an upcoming expiry — this
naturally covers both "this month's monthly hasn't happened yet" (uses
this month) and "it already passed" (uses next month) with no special
month-stepping logic, and it's also naturally correct for indices where
NSE/BSE have discontinued weekly expiries (BANKNIFTY/FINNIFTY/
MIDCPNIFTY/BANKEX as of 2025) — there, CURRENT_WEEKLY and MONTHLY
resolve to the same date, which is expected, not a bug.

NEXT_WEEKLY on one of those monthly-only indices resolves to next
month's expiry (the second-nearest real date the exchange reports) —
the "weekly" label is a slight misnomer for those specific indices, but
the value itself is still real and useful, not an error case.
"""

from datetime import date

from src.domain.entities.expiry_selection import ExpirySelectionMode
from src.services.expiry_resolver import ExpiryResolver


class ExpirySelector:
    def __init__(self, expiry_resolver: ExpiryResolver) -> None:
        self._expiry_resolver = expiry_resolver

    def resolve(
        self,
        available_expiries: list[date],
        as_of: date,
        mode: ExpirySelectionMode,
        custom_expiry: date | None = None,
    ) -> date:
        if mode == ExpirySelectionMode.CURRENT_WEEKLY:
            return self._expiry_resolver.resolve_current_expiry(available_expiries, as_of)

        upcoming = sorted(e for e in available_expiries if e >= as_of)
        if not upcoming:
            raise ValueError(f"No expiry available on or after {as_of.isoformat()} in {available_expiries}")

        if mode == ExpirySelectionMode.NEXT_WEEKLY:
            if len(upcoming) < 2:
                raise ValueError(f"No next expiry available after {upcoming[0].isoformat()} — only one upcoming expiry reported")
            return upcoming[1]
        if mode == ExpirySelectionMode.MONTHLY:
            return self._resolve_monthly(upcoming)
        if mode == ExpirySelectionMode.CUSTOM:
            if custom_expiry is None:
                raise ValueError("CUSTOM expiry selection requires custom_expiry")
            if custom_expiry not in available_expiries:
                raise ValueError(f"{custom_expiry.isoformat()} is not a real expiry reported by the exchange")
            return custom_expiry
        raise ValueError(f"Unknown expiry selection mode: {mode}")

    @staticmethod
    def _resolve_monthly(upcoming: list[date]) -> date:
        nearest_month = (upcoming[0].year, upcoming[0].month)
        same_month = [e for e in upcoming if (e.year, e.month) == nearest_month]
        return max(same_month)
