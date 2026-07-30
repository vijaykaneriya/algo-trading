"""
services/scanner_configuration.py

ScannerConfiguration — every tunable the pipeline, filters, and scorer
read, built once from Settings in the DI layer ("never hardcode values").
Deliberately mutable (not frozen), same reasoning as RiskManagerConfig
(Step 11) and InstrumentSelectionConfig (Step 10.5): POST /scanner/config
mutates this object's fields in place, and every filter/the scorer
holding a reference sees the update immediately.

Scoring weights (weight_*) don't need to sum to 1 — CandidateScorer
normalizes by the sum of enabled weights, so setting a weight to 0
effectively removes that factor from scoring without needing a separate
enable flag for each one.

min_liquidity_score defaults to 0.0 (never rejects) rather than some
guessed threshold — the spec describes HOW to calculate liquidity score
but never states a business threshold for it, so the honest default is
"compute it, surface it, but don't gate on it until you tell me a real
number" via POST /scanner/config.
"""

from dataclasses import dataclass


@dataclass
class ScannerConfiguration:
    # Premium Filter
    min_premium: float
    max_premium: float

    # Volume Filter
    min_volume: int
    enable_volume_filter: bool

    # Liquidity Filter
    enable_liquidity_filter: bool
    min_liquidity_score: float

    # Spread Filter
    max_spread_percent: float
    enable_spread_filter: bool

    # Price Movement Filter
    no_movement_duration_seconds: float
    price_spike_percent: float

    # Fresh Data Filter
    max_data_age_seconds: float

    # Candidate ranking
    max_candidates: int

    # Scheduling
    scanner_interval_seconds: float

    # Cache
    score_cache_ttl_seconds: float

    # Candidate scoring weights (relative, normalized by CandidateScorer)
    weight_liquidity: float
    weight_volume: float
    weight_premium_quality: float
    weight_spread: float
    weight_price_stability: float
    weight_freshness: float
    weight_atm_proximity: float
