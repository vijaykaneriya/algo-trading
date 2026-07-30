"""
services/strike_calculator.py

StrikeCalculator — pure arithmetic, no I/O, no config held internally
(strike_interval/monitor_range are passed as arguments, not injected via
constructor) so it stays trivially reusable for any underlying with a
different strike spacing (NIFTY=50, BANKNIFTY=100, SENSEX=100, ...)
without needing a separate instance per underlying.
"""


class StrikeCalculator:
    def calculate_atm(self, spot_price: float, strike_interval: float) -> float:
        """
        Nearest multiple of `strike_interval` to `spot_price`.
        Example (from the spec): spot=24334, interval=50 -> 24350.
        """
        return round(spot_price / strike_interval) * strike_interval

    def generate_strikes(self, atm_strike: float, strike_interval: float, monitor_range: int) -> list[float]:
        """ATM-monitor_range .. ATM .. ATM+monitor_range, ascending."""
        return [atm_strike + (offset * strike_interval) for offset in range(-monitor_range, monitor_range + 1)]
