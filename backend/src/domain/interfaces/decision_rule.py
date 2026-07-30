"""
domain/interfaces/decision_rule.py

DecisionRule — the Strategy pattern applied to trade-signal approval,
mirroring RiskRule (Step 11) and ScannerFilter (Step 10.6) exactly.
DecisionPipeline depends only on this abstraction; adding an new rule
later means writing one class and inserting it into the ordered list
DecisionPipeline is built with (api/dependencies/decision.py) — the
pipeline's evaluation loop never changes (Open/Closed), which is what
makes "Future-ready for additional rules" true architecturally, not just
by promise.

check() must stay a pure, side-effect-free predicate — same convention
and same reasoning as RiskRule's docstring: a rule evaluated for a
request that's ultimately rejected by some OTHER, later rule must never
have corrupted its own state in the process.

DecisionContext lives in services/ (it aggregates a DecisionConfiguration
reference, a services-layer concept — same reason ScannerContext isn't a
domain entity either), so the import here is TYPE_CHECKING-guarded to
avoid a runtime domain -> services dependency, exactly like
domain/interfaces/scanner_filter.py.
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult

if TYPE_CHECKING:
    from src.services.decision_context import DecisionContext


class DecisionRule(ABC):
    """One independent, configurable decision check."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique rule name (e.g. 'Market Context') — surfaced directly in DecisionResult.decision_reasons."""
        raise NotImplementedError

    @abstractmethod
    def check(self, request: DecisionRequest, context: "DecisionContext") -> DecisionRuleResult:
        """Pure evaluation — must not mutate the rule's own state."""
        raise NotImplementedError
