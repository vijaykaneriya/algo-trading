"""
services/strike_selector.py

StrikeSelector — turns a StrikeSelectionMode + ATM strike into a real
target strike price. Pure arithmetic, no I/O, no config held internally
— same "no state, everything passed per call" philosophy as
StrikeCalculator (services/strike_calculator.py), which this builds on
top of rather than duplicating (ATM itself is still
StrikeCalculator.calculate_atm()'s job).

ITM/OTM direction depends on option_type — this is the one piece of
real domain knowledge here, not arbitrary:
  - A CALL is in-the-money BELOW the spot price (you can buy the
    underlying cheaper than the market) and out-of-the-money ABOVE it.
  - A PUT is the mirror image: in-the-money ABOVE spot, out-of-the-money
    BELOW it.
"Deep" ITM/OTM is the same direction, further out — how many strike
intervals is a configured value (Settings.instrument_deep_itm_otm_strike_count),
passed in per call rather than hardcoded, matching this codebase's "no
hardcoded business thresholds" rule.
"""

from src.domain.entities.position import OptionType
from src.domain.entities.strike_selection import StrikeSelectionMode

_ATM_OFFSETS = {
    StrikeSelectionMode.ATM_PLUS_1: 1,
    StrikeSelectionMode.ATM_PLUS_2: 2,
    StrikeSelectionMode.ATM_PLUS_3: 3,
    StrikeSelectionMode.ATM_MINUS_1: -1,
    StrikeSelectionMode.ATM_MINUS_2: -2,
    StrikeSelectionMode.ATM_MINUS_3: -3,
}


class StrikeSelector:
    def calculate_target_strike(
        self,
        atm_strike: float,
        strike_interval: float,
        mode: StrikeSelectionMode,
        option_type: OptionType,
        deep_offset_count: int,
        custom_offset: int | None = None,
    ) -> float:
        if mode == StrikeSelectionMode.ATM:
            return atm_strike
        if mode in _ATM_OFFSETS:
            return atm_strike + _ATM_OFFSETS[mode] * strike_interval
        if mode == StrikeSelectionMode.ITM:
            return self._itm_otm_strike(atm_strike, strike_interval, option_type, offset=1, itm=True)
        if mode == StrikeSelectionMode.DEEP_ITM:
            return self._itm_otm_strike(atm_strike, strike_interval, option_type, offset=deep_offset_count, itm=True)
        if mode == StrikeSelectionMode.OTM:
            return self._itm_otm_strike(atm_strike, strike_interval, option_type, offset=1, itm=False)
        if mode == StrikeSelectionMode.DEEP_OTM:
            return self._itm_otm_strike(atm_strike, strike_interval, option_type, offset=deep_offset_count, itm=False)
        if mode == StrikeSelectionMode.CUSTOM_OFFSET:
            if custom_offset is None:
                raise ValueError("CUSTOM_OFFSET strike selection requires custom_offset")
            return atm_strike + custom_offset * strike_interval
        raise ValueError(f"Unknown strike selection mode: {mode}")

    @staticmethod
    def _itm_otm_strike(atm_strike: float, strike_interval: float, option_type: OptionType, offset: int, itm: bool) -> float:
        is_call = option_type == OptionType.CALL
        direction = -1 if is_call == itm else 1
        return atm_strike + direction * offset * strike_interval
