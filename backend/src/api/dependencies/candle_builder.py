"""
api/dependencies/candle_builder.py

FastAPI dependency provider for CandleBuilder.

Extracted from api/dependencies/orchestrator.py::_build_live_signal_router()
(which used to construct its own CandleBuilder inline, the only place
that ever did) so LiveSignalRouter and LiveStrategyRuntime can share the
one real instance ticks actually flow into — a second, separate
CandleBuilder instance would never see a single tick, silently making
any subscriber on it dead code.
"""

from typing import Annotated

from fastapi import Depends

from src.core.config import get_settings
from src.domain.entities.timeframe import Timeframe
from src.services.candle_builder import CandleBuilder

_settings = get_settings()
_candle_builder = CandleBuilder(timeframes=[Timeframe(_settings.orchestrator_live_signal_timeframe)])


def get_candle_builder() -> CandleBuilder:
    return _candle_builder


CandleBuilderDep = Annotated[CandleBuilder, Depends(get_candle_builder)]
