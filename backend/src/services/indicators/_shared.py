"""
services/indicators/_shared.py

Small numeric helpers shared by multiple indicator calculators.
Not part of the public API — imported only by sibling calculator modules.
"""


def validate_period(period: int, *, name: str) -> None:
    """Shared bounds check so every calculator rejects bad periods the same way."""
    if period <= 0:
        raise ValueError(f"{name}: period must be a positive integer, got {period}")
    if period > 1000:
        raise ValueError(f"{name}: period {period} is unreasonably large (max 1000)")


def ema_series(values: list[float], period: int) -> list[float]:
    """
    Exponential moving average over a plain float series.

    Seeded with a simple average of the first `period` values (the
    conventional approach — TradingView's ta.ema converges to the same
    values after the warm-up window regardless of seeding method), then:
        ema[i] = value[i] * alpha + ema[i-1] * (1 - alpha),  alpha = 2 / (period + 1)

    Returns one value per input starting at index `period - 1`, i.e.
    len(result) == len(values) - period + 1. Returns [] if there isn't
    even one full window of data.
    """
    if len(values) < period:
        return []

    alpha = 2 / (period + 1)
    seed = sum(values[:period]) / period
    result = [seed]
    for value in values[period:]:
        result.append(value * alpha + result[-1] * (1 - alpha))
    return result
