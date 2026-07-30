"""
services/scanner_filters/volume_filter.py

VolumeFilter — rejects contracts below the configured minimum volume.
Config-gated via enable_volume_filter, per the spec's explicit toggle
list (Liquidity/Spread/Volume are the three filters the spec calls out
as independently switchable).
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class VolumeFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Volume Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        config = context.config
        if not config.enable_volume_filter:
            return FilterResult(passed=True)
        volume = candidate.volume or 0
        if volume < config.min_volume:
            return FilterResult(passed=False, reason=f"Volume {volume} below minimum {config.min_volume}")
        return FilterResult(passed=True)
