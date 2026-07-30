"""
domain/entities/candidate_instrument.py

CandidateInstrument — one option contract as the Market Scanner sees it:
InstrumentMetadata's identity fields (trading_symbol, strike, option_type,
expiry, security_id, status) plus the live market-data fields the scanner
actually filters/scores on (ltp, volume, bid, ask, bid_qty, ask_qty, oi)
and the pipeline's own bookkeeping (liquidity_score, scanner_score,
validation_status, accepted_filters, rejected_filters).

Why not just reuse InstrumentMetadata? It has no volume/bid/ask/oi —
those are live tick fields, not something the option-chain snapshot the
Instrument Selection Engine builds from carries continuously. Rather
than modify that frozen entity, the scanner builds its own, richer view
on top of it (see services/scanner_engine.py::_build_candidate).

bid_qty/ask_qty/oi are additive beyond the spec's literal output list —
kept because LiquidityFilter's score calculation needs them and a
future consumer (order sizing) benefits from having them on hand,
exactly the same reasoning Step 10.5 used to add security_id.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.position import OptionType


class ValidationStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


@dataclass(frozen=True, slots=True)
class FilterResult:
    """What one ScannerFilter.evaluate() call decides — mirrors RiskRule's RuleResult."""

    passed: bool
    reason: str | None = None


@dataclass(slots=True)
class CandidateInstrument:
    """One instrument as it moves through the scanner pipeline. Mutated in place per stage."""

    trading_symbol: str
    security_id: str
    strike: float
    option_type: OptionType
    expiry: date
    status: InstrumentStatus

    ltp: float | None
    volume: int | None
    bid: float | None
    ask: float | None
    bid_qty: int | None = None
    ask_qty: int | None = None
    oi: int | None = None

    liquidity_score: float = 0.0
    scanner_score: float = 0.0
    validation_status: ValidationStatus = ValidationStatus.REJECTED
    accepted_filters: list[str] = field(default_factory=list)
    rejected_filters: list[str] = field(default_factory=list)
    timestamp: datetime | None = None
    exchange_segment: str | None = None  # e.g. "NSE_FNO" — the segment THIS CONTRACT trades in, distinct from the underlying's own segment; needed downstream to subscribe live ticks for it (see PositionPriceRouter)

    @property
    def key(self) -> str:
        """Unique identity — same shape as InstrumentMetadata.key, for ranking-diff comparisons."""
        return f"{self.trading_symbol}:{self.expiry.isoformat()}:{self.strike}:{self.option_type.value}"
