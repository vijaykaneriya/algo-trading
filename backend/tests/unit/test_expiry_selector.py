"""
tests/unit/test_expiry_selector.py

Instrument Selection Framework — ExpirySelector. Pure, no I/O — real
ExpiryResolver reused for CURRENT_WEEKLY, no mocks needed anywhere.
"""

from datetime import date

import pytest

from src.domain.entities.expiry_selection import ExpirySelectionMode
from src.services.expiry_resolver import ExpiryResolver
from src.services.expiry_selector import ExpirySelector

_AS_OF = date(2026, 7, 26)

# A NIFTY-shaped weekly ladder spanning three calendar months.
_WEEKLY = [
    date(2026, 7, 28), date(2026, 7, 31),
    date(2026, 8, 7), date(2026, 8, 14), date(2026, 8, 21), date(2026, 8, 28),
    date(2026, 9, 4), date(2026, 9, 11), date(2026, 9, 18), date(2026, 9, 25),
]

# A BANKNIFTY-shaped monthly-only ladder — one expiry per month.
_MONTHLY_ONLY = [date(2026, 7, 28), date(2026, 8, 25), date(2026, 9, 29)]


def _selector() -> ExpirySelector:
    return ExpirySelector(ExpiryResolver())


class TestCurrentWeekly:
    def test_returns_the_nearest_upcoming_expiry(self):
        assert _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.CURRENT_WEEKLY) == date(2026, 7, 28)

    def test_monthly_only_index_current_weekly_is_just_the_one_expiry(self):
        assert _selector().resolve(_MONTHLY_ONLY, _AS_OF, ExpirySelectionMode.CURRENT_WEEKLY) == date(2026, 7, 28)


class TestNextWeekly:
    def test_returns_the_second_nearest_expiry(self):
        assert _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.NEXT_WEEKLY) == date(2026, 7, 31)

    def test_monthly_only_index_next_weekly_is_next_months_expiry(self):
        """The 'weekly' label is a slight misnomer here, but the value is still real and correct."""
        assert _selector().resolve(_MONTHLY_ONLY, _AS_OF, ExpirySelectionMode.NEXT_WEEKLY) == date(2026, 8, 25)

    def test_raises_when_only_one_expiry_remains(self):
        with pytest.raises(ValueError, match="No next expiry"):
            _selector().resolve([date(2026, 7, 28)], _AS_OF, ExpirySelectionMode.NEXT_WEEKLY)


class TestMonthly:
    def test_returns_the_last_expiry_in_the_nearest_month_with_expiries_left(self):
        assert _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.MONTHLY) == date(2026, 7, 31)

    def test_rolls_to_next_month_once_current_months_expiries_are_exhausted(self):
        as_of_after_july = date(2026, 8, 1)
        assert _selector().resolve(_WEEKLY, as_of_after_july, ExpirySelectionMode.MONTHLY) == date(2026, 8, 28)

    def test_monthly_only_index_monthly_equals_current_weekly(self):
        """No weekly cadence left for this index — Current Weekly and Monthly correctly coincide, not a bug."""
        current_weekly = _selector().resolve(_MONTHLY_ONLY, _AS_OF, ExpirySelectionMode.CURRENT_WEEKLY)
        monthly = _selector().resolve(_MONTHLY_ONLY, _AS_OF, ExpirySelectionMode.MONTHLY)
        assert current_weekly == monthly == date(2026, 7, 28)


class TestCustom:
    def test_accepts_a_real_reported_expiry(self):
        assert _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.CUSTOM, custom_expiry=date(2026, 9, 11)) == date(2026, 9, 11)

    def test_rejects_a_date_the_exchange_never_reported(self):
        with pytest.raises(ValueError, match="not a real expiry"):
            _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.CUSTOM, custom_expiry=date(2026, 7, 30))

    def test_missing_custom_expiry_raises(self):
        with pytest.raises(ValueError, match="custom_expiry"):
            _selector().resolve(_WEEKLY, _AS_OF, ExpirySelectionMode.CUSTOM, custom_expiry=None)


class TestNoExpiriesAvailable:
    def test_raises_when_everything_has_already_expired(self):
        past = date(2027, 1, 1)
        with pytest.raises(ValueError, match="No expiry available"):
            _selector().resolve(_WEEKLY, past, ExpirySelectionMode.MONTHLY)
