"""
services/candidate_scorer.py

CandidateScorer — turns an ACCEPTED candidate into a single 0-100
scanner_score, from the seven factors the spec names: Liquidity, Volume,
Premium Quality, Spread, Price Stability, Freshness, Nearest ATM. Only
called for candidates that already passed every pipeline filter — a
rejected candidate's score is meaningless and is never computed (see
ScannerEngine.run()).

Each factor is normalized to [0, 1] independently, then combined as a
weighted average using ScannerConfiguration's weight_* fields (any
weight can be set to 0 via POST /scanner/config to remove that factor
entirely, without a separate enable flag per factor).

Why these particular normalizations, briefly:
  - liquidity: LiquidityFilter already produces a 0-100 score; just /100.
  - volume: saturates at 3x the configured minimum volume — reuses an
    existing setting rather than inventing a new "reference volume"
    the spec never asked for.
  - premium_quality: peaks at the midpoint of [min_premium, max_premium]
    and falls off toward either edge — a contract sitting exactly at
    the boundary of the accepted range is a weaker candidate than one
    comfortably in the middle, even though both technically pass
    PremiumFilter.
  - spread: tighter spread (relative to max_spread_percent) scores
    higher; unknown bid/ask scores a neutral 0.5 rather than being
    silently rewarded or punished, for candidates where SpreadFilter is
    disabled and bid/ask was never required.
  - price_stability: coefficient of variation across the recorded price
    history (ScannerCache) — lower variance scores higher. Too little
    history (<2 samples) scores a neutral 1.0: "no evidence of
    instability yet" is not the same claim as "confirmed stable."
  - freshness: linear falloff from 1.0 (just ticked) to 0.0 (at
    max_data_age_seconds — the same threshold FreshDataFilter gates on).
  - atm_proximity: relative distance from the current ATM strike,
    normalized against 5% of the ATM's own price level — dimensionless,
    so it behaves consistently whether the underlying trades in the
    hundreds (a stock) or the tens of thousands (an index), without any
    new strike-interval config leaking into this module.
"""

from src.domain.entities.candidate_instrument import CandidateInstrument
from src.services.scanner_context import ScannerContext


class CandidateScorer:
    def score(self, candidate: CandidateInstrument, context: ScannerContext) -> float:
        config = context.config
        fingerprint = (
            candidate.ltp, candidate.volume, candidate.bid, candidate.ask,
            candidate.liquidity_score, context.current_atm,
        )
        cached = context.cache.get_score(candidate.key, fingerprint)
        if cached is not None:
            return cached

        factors = {
            "liquidity": self._liquidity_factor(candidate),
            "volume": self._volume_factor(candidate, config.min_volume),
            "premium_quality": self._premium_quality_factor(candidate, config.min_premium, config.max_premium),
            "spread": self._spread_factor(candidate, config.max_spread_percent),
            "price_stability": self._price_stability_factor(candidate, context),
            "freshness": self._freshness_factor(candidate, context, config.max_data_age_seconds),
            "atm_proximity": self._atm_proximity_factor(candidate, context.current_atm),
        }
        weights = {
            "liquidity": config.weight_liquidity,
            "volume": config.weight_volume,
            "premium_quality": config.weight_premium_quality,
            "spread": config.weight_spread,
            "price_stability": config.weight_price_stability,
            "freshness": config.weight_freshness,
            "atm_proximity": config.weight_atm_proximity,
        }

        total_weight = sum(weights.values())
        if total_weight <= 0:
            total_weight = len(weights)
            weights = {k: 1.0 for k in weights}

        weighted_sum = sum(weights[k] * factors[k] for k in factors)
        score = round((weighted_sum / total_weight) * 100, 2)

        context.cache.set_score(candidate.key, fingerprint, score)
        return score

    @staticmethod
    def _liquidity_factor(candidate: CandidateInstrument) -> float:
        return max(0.0, min(1.0, candidate.liquidity_score / 100))

    @staticmethod
    def _volume_factor(candidate: CandidateInstrument, min_volume: int) -> float:
        reference = max(min_volume, 1) * 3
        return max(0.0, min(1.0, (candidate.volume or 0) / reference))

    @staticmethod
    def _premium_quality_factor(candidate: CandidateInstrument, min_premium: float, max_premium: float) -> float:
        if candidate.ltp is None:
            return 0.0
        mid = (min_premium + max_premium) / 2
        half_range = (max_premium - min_premium) / 2
        if half_range <= 0:
            return 1.0
        return max(0.0, min(1.0, 1 - abs(candidate.ltp - mid) / half_range))

    @staticmethod
    def _spread_factor(candidate: CandidateInstrument, max_spread_percent: float) -> float:
        if candidate.bid is None or candidate.ask is None or not candidate.ltp:
            return 0.5
        if max_spread_percent <= 0:
            return 0.5
        spread_percent = ((candidate.ask - candidate.bid) / candidate.ltp) * 100
        return max(0.0, min(1.0, 1 - (spread_percent / max_spread_percent)))

    @staticmethod
    def _price_stability_factor(candidate: CandidateInstrument, context: ScannerContext) -> float:
        history = context.cache.get_price_history(candidate.key)
        prices = [p for p, _ in history]
        if len(prices) < 2:
            return 1.0
        mean = sum(prices) / len(prices)
        if mean <= 0:
            return 1.0
        variance = sum((p - mean) ** 2 for p in prices) / len(prices)
        coefficient_of_variation = (variance ** 0.5) / mean
        return max(0.0, min(1.0, 1 - coefficient_of_variation))

    @staticmethod
    def _freshness_factor(candidate: CandidateInstrument, context: ScannerContext, max_data_age_seconds: float) -> float:
        if candidate.timestamp is None or max_data_age_seconds <= 0:
            return 0.0
        age_seconds = (context.now - candidate.timestamp).total_seconds()
        return max(0.0, min(1.0, 1 - (age_seconds / max_data_age_seconds)))

    @staticmethod
    def _atm_proximity_factor(candidate: CandidateInstrument, current_atm: float | None) -> float:
        if current_atm is None or current_atm <= 0:
            return 0.5
        reference = max(current_atm * 0.05, 1.0)
        distance = abs(candidate.strike - current_atm)
        return max(0.0, min(1.0, 1 - (distance / reference)))
