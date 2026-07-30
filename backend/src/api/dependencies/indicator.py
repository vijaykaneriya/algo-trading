"""
api/dependencies/indicator.py

FastAPI dependency provider for IndicatorService.

IndicatorService has no external dependencies — it's pure calculation
over candles already fetched by HistoricalDataService — so this provider
just constructs one per request. No client, no config needed.
"""

from typing import Annotated

from fastapi import Depends

from src.services.indicator_service import IndicatorService


def get_indicator_service() -> IndicatorService:
    return IndicatorService()


IndicatorServiceDep = Annotated[IndicatorService, Depends(get_indicator_service)]
