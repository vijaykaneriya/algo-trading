"""
domain/interfaces/signal_evaluator.py

Base contract every signal-generating strategy must implement — the
Strategy design pattern applied to one-shot signal evaluation.

Why a separate interface from domain/interfaces/strategy.py's `Strategy`?
  `Strategy` is for continuous, tick-driven evaluation: a strategy owns
  internal state built up one candle at a time via on_new_candle(), the
  shape CandleBuilder's live feed naturally produces. A SignalEvaluator is
  stateless and evaluates a single, fully-formed snapshot (the latest
  closed candle plus the indicator values at that point and the one
  before it) — the shape SignalEngine's REST-driven "fetch history,
  compute indicators, evaluate once" flow naturally produces. Forcing
  both use cases through one interface would mean either streaming
  strategies fake having a full SignalContext up front, or batch
  evaluators fake being stateful. Keeping them separate keeps each
  contract honest about what it actually needs.

SignalEngine depends only on this abstraction, never on a concrete
evaluator's rules. Adding a new strategy later means writing one new
SignalEvaluator subclass and registering it with SignalEngine — nothing
about SignalEngine itself changes (Open/Closed Principle).
"""

from abc import ABC, abstractmethod

from src.domain.entities.signal import Signal
from src.domain.entities.signal_context import SignalContext


class SignalEvaluator(ABC):
    """Abstract base for one signal-generating strategy's decision logic."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique strategy name (e.g. 'EMA_9_21_RSI_VWAP')."""
        raise NotImplementedError

    @abstractmethod
    def evaluate(self, context: SignalContext) -> Signal:
        """
        Decide BUY_CALL / BUY_PUT / HOLD for the latest closed candle in `context`.

        Must always return exactly one Signal — HOLD is the answer when no
        condition set is fully met; never None, never an exception for
        "no opinion."
        """
        raise NotImplementedError
