"""
services/decision_configuration.py

DecisionConfiguration — every tunable DecisionValidator, the six
DecisionRule implementations, and ConfidenceScorer read, built once from
Settings ("read from configuration... never hardcode values").
Deliberately mutable, same reasoning as every other *Config dataclass in
this codebase: POST /decision/config mutates fields in place.

Two distinct timing knobs, matching the spec's own separate examples:
  - duplicate_window_seconds: catches the SAME (symbol, strategy,
    signal_timestamp) being resubmitted — a literal retry of a historical
    signal, which is never valid to reprocess. Rule: DuplicateSignalRule
    -> REJECTED.
  - cooldown_seconds: blocks a NEW signal for a symbol that was APPROVED
    too recently — a timing gate that resolves itself once the cooldown
    elapses. Rule: DuplicateSignalRule -> WAIT (see that rule's docstring
    for why both live in the same rule class).

max_pending_decisions caps how many WAIT-outcome decisions the cache
tracks concurrently across all symbols — once at the cap, a decision
that would otherwise be WAIT is downgraded to REJECTED instead (a safety
valve against unbounded pending state), see DecisionEngine.
"""

from dataclasses import dataclass

from src.domain.entities.market_session import MarketSession


@dataclass
class DecisionConfiguration:
    min_confidence_score: float
    cooldown_seconds: float
    duplicate_window_seconds: float
    allowed_sessions: frozenset[MarketSession]
    max_pending_decisions: int
    stale_data_max_age_seconds: float

    decision_cache_ttl_seconds: float
    history_max_size: int

    weight_strategy_confidence: float
    weight_scanner_score: float
    weight_context_score: float
    weight_data_freshness: float
