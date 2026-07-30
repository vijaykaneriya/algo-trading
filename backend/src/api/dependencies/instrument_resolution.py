"""
api/dependencies/instrument_resolution.py

FastAPI dependency provider for InstrumentResolutionService — reuses
the existing shared DhanInstrumentProvider/InstrumentCache singletons
from api/dependencies/instrument.py (never a second Dhan client) plus
the new IndexUnderlyingRegistry/StrikeSelector/ExpirySelector pieces.
Module-level singleton, same shape as every other engine in this
package.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.index_underlying import get_index_underlying_registry
from src.api.dependencies.instrument import get_instrument_cache, get_instrument_provider
from src.core.config import get_settings
from src.services.expiry_resolver import ExpiryResolver
from src.services.expiry_selector import ExpirySelector
from src.services.instrument_resolution_service import InstrumentResolutionService
from src.services.strike_selector import StrikeSelector

_settings = get_settings()
_service = InstrumentResolutionService(
    provider=get_instrument_provider(),
    cache=get_instrument_cache(),
    underlying_registry=get_index_underlying_registry(),
    strike_selector=StrikeSelector(),
    expiry_selector=ExpirySelector(ExpiryResolver()),
    default_monitor_range=_settings.instrument_monitor_range,
    deep_offset_count=_settings.instrument_deep_itm_otm_strike_count,
)


def get_instrument_resolution_service() -> InstrumentResolutionService:
    return _service


InstrumentResolutionServiceDep = Annotated[InstrumentResolutionService, Depends(get_instrument_resolution_service)]
