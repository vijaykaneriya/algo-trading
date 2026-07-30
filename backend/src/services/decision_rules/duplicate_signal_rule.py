"""
services/decision_rules/duplicate_signal_rule.py

DuplicateSignalRule — "Check Duplicate Signals" + spec's "Support
configurable cool-down periods." Two independent checks against
DecisionCache (injected, read-only from this rule's side — recording a
NEW decision happens in DecisionEngine, after the whole pipeline
completes, never here):

  - Exact duplicate: the identical (symbol, strategy, signal_timestamp)
    was already decided within duplicate_window_seconds -> REJECTED.
    Resubmitting the same historical signal is never valid to reprocess.
  - Cooldown: this symbol was APPROVED too recently
    (cooldown_seconds) -> WAIT. A timing gate that resolves itself, the
    one case in this module where a failed check means WAIT instead of
    REJECTED (see DecisionRuleResult.wait).

check() only reads DecisionCache — consistent with the "rules never
mutate state" convention documented on DecisionRule; the eventual
outcome (and whether to actually record a new hold) is decided by
DecisionEngine after every rule has run.
"""

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_cache import DecisionCache
from src.services.decision_context import DecisionContext


class DuplicateSignalRule(DecisionRule):
    def __init__(self, cache: DecisionCache) -> None:
        self._cache = cache

    @property
    def name(self) -> str:
        return "Duplicate Signal"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if self._cache.is_duplicate_signal(request):
            return DecisionRuleResult(
                passed=False,
                reason=f"Duplicate signal already decided for '{request.symbol}' at {request.signal_timestamp.isoformat()}",
            )

        cooldown_remaining = self._cache.get_cooldown_remaining_seconds(request.symbol, context.now)
        if cooldown_remaining > 0:
            return DecisionRuleResult(
                passed=False, wait=True,
                reason=f"Cooldown active for '{request.symbol}' — {cooldown_remaining:.1f}s remaining",
            )

        return DecisionRuleResult(passed=True)
