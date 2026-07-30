"""
services/confidence_scorer.py

ConfidenceScorer — the spec's "Confidence Score": a normalized 0-100
weighted combination of strategy confidence, scanner score, market
context score, and data freshness, config-driven weights only (same
design language as CandidateScorer/ContextScorer — structural per-factor
normalization, configurable weights, no hardcoded point tables).

Missing strategy_confidence (the caller didn't supply one — it's
optional on DecisionRequest, since not every strategy computes its own
confidence yet) defaults to a neutral 0.5 (50/100) rather than 0 (which
would unfairly punish every strategy that simply doesn't report
confidence) or 1.0 (which would blindly trust it) — the same "unknown is
neutral, not penalized or rewarded" principle CandidateScorer applied to
missing spread data in Step 10.6.

Future multi-strategy voting (spec: "Future support for multiple
strategy voting"): this method takes ONE DecisionRequest today, matching
"the design must support one strategy today... without architectural
changes." The natural extension point is here — a future version would
accept a list of (strategy_name, confidence) pairs instead of a single
strategy_confidence and fold them into the strategy_confidence factor
(e.g. averaged or weighted by each strategy's own historical accuracy)
before this same weighting formula runs; nothing else in this class
would need to change.
"""

from src.domain.entities.decision import DecisionRequest
from src.services.decision_context import DecisionContext

_DEFAULT_STRATEGY_CONFIDENCE = 50.0


class ConfidenceScorer:
    def score(self, request: DecisionRequest, context: DecisionContext) -> float:
        config = context.config

        strategy_confidence = request.strategy_confidence
        if strategy_confidence is None:
            strategy_confidence = _DEFAULT_STRATEGY_CONFIDENCE

        scanner_score = context.candidate.scanner_score if context.candidate is not None else 0.0
        context_score = context.market_context.score.value if context.market_context is not None else 0.0

        factors = {
            "strategy_confidence": strategy_confidence / 100,
            "scanner_score": scanner_score / 100,
            "context_score": context_score / 100,
            "data_freshness": self._freshness_factor(context),
        }
        weights = {
            "strategy_confidence": config.weight_strategy_confidence,
            "scanner_score": config.weight_scanner_score,
            "context_score": config.weight_context_score,
            "data_freshness": config.weight_data_freshness,
        }

        total_weight = sum(weights.values())
        if total_weight <= 0:
            total_weight = len(weights)
            weights = dict.fromkeys(weights, 1.0)

        return round(sum(weights[k] * factors[k] for k in factors) / total_weight * 100, 2)

    @staticmethod
    def _freshness_factor(context: DecisionContext) -> float:
        if context.candidate is None or context.candidate.timestamp is None:
            return 0.0
        max_age = max(context.config.stale_data_max_age_seconds, 0.0001)
        age_seconds = (context.now - context.candidate.timestamp).total_seconds()
        return max(0.0, min(1.0, 1 - age_seconds / max_age))
