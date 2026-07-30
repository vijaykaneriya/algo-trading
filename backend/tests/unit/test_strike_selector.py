"""
tests/unit/test_strike_selector.py

Instrument Selection Framework — StrikeSelector. Pure arithmetic, no
fixtures needed. NIFTY-shaped numbers throughout (atm=25000, interval=50)
for readability, but nothing here is NIFTY-specific.
"""

import pytest

from src.domain.entities.position import OptionType
from src.domain.entities.strike_selection import StrikeSelectionMode
from src.services.strike_selector import StrikeSelector

_ATM = 25000.0
_INTERVAL = 50.0
_DEEP = 5


def _strike(mode: StrikeSelectionMode, option_type: OptionType, custom_offset: int | None = None) -> float:
    return StrikeSelector().calculate_target_strike(_ATM, _INTERVAL, mode, option_type, deep_offset_count=_DEEP, custom_offset=custom_offset)


class TestAtmAndOffsets:
    def test_atm_is_unchanged(self):
        assert _strike(StrikeSelectionMode.ATM, OptionType.CALL) == 25000.0

    @pytest.mark.parametrize(
        "mode,expected",
        [
            (StrikeSelectionMode.ATM_PLUS_1, 25050.0),
            (StrikeSelectionMode.ATM_PLUS_2, 25100.0),
            (StrikeSelectionMode.ATM_PLUS_3, 25150.0),
            (StrikeSelectionMode.ATM_MINUS_1, 24950.0),
            (StrikeSelectionMode.ATM_MINUS_2, 24900.0),
            (StrikeSelectionMode.ATM_MINUS_3, 24850.0),
        ],
    )
    def test_atm_offsets_are_direction_agnostic(self, mode, expected):
        """ATM+N/-N mean the same strike regardless of CALL or PUT — direction is purely 'N intervals above/below ATM'."""
        assert _strike(mode, OptionType.CALL) == expected
        assert _strike(mode, OptionType.PUT) == expected


class TestItmOtmCallDirection:
    def test_call_itm_is_below_spot(self):
        assert _strike(StrikeSelectionMode.ITM, OptionType.CALL) == 24950.0

    def test_call_deep_itm_is_further_below_spot(self):
        assert _strike(StrikeSelectionMode.DEEP_ITM, OptionType.CALL) == 25000.0 - _DEEP * _INTERVAL

    def test_call_otm_is_above_spot(self):
        assert _strike(StrikeSelectionMode.OTM, OptionType.CALL) == 25050.0

    def test_call_deep_otm_is_further_above_spot(self):
        assert _strike(StrikeSelectionMode.DEEP_OTM, OptionType.CALL) == 25000.0 + _DEEP * _INTERVAL


class TestItmOtmPutDirectionIsMirrored:
    def test_put_itm_is_above_spot(self):
        assert _strike(StrikeSelectionMode.ITM, OptionType.PUT) == 25050.0

    def test_put_deep_itm_is_further_above_spot(self):
        assert _strike(StrikeSelectionMode.DEEP_ITM, OptionType.PUT) == 25000.0 + _DEEP * _INTERVAL

    def test_put_otm_is_below_spot(self):
        assert _strike(StrikeSelectionMode.OTM, OptionType.PUT) == 24950.0

    def test_put_deep_otm_is_further_below_spot(self):
        assert _strike(StrikeSelectionMode.DEEP_OTM, OptionType.PUT) == 25000.0 - _DEEP * _INTERVAL


class TestCustomOffset:
    def test_positive_offset_moves_above_atm(self):
        assert _strike(StrikeSelectionMode.CUSTOM_OFFSET, OptionType.CALL, custom_offset=4) == 25200.0

    def test_negative_offset_moves_below_atm(self):
        assert _strike(StrikeSelectionMode.CUSTOM_OFFSET, OptionType.CALL, custom_offset=-4) == 24800.0

    def test_missing_offset_raises(self):
        with pytest.raises(ValueError, match="custom_offset"):
            _strike(StrikeSelectionMode.CUSTOM_OFFSET, OptionType.CALL, custom_offset=None)
