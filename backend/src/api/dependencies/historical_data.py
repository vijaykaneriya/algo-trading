"""
api/dependencies/historical_data.py

FastAPI dependency providers for the Historical Data module.

Why build the repository here instead of at app startup?
  - Keeps DhanHistoricalDataRepository/DhanService construction cheap
    and request-scoped, matching the existing pattern in
    api/dependencies/dhan.py — no shared mutable state to manage.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.dhan import get_dhan_client
from src.core.config import Settings, get_settings
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.historical_data_repository import DhanHistoricalDataRepository
from src.services.dhan_service import DhanService
from src.services.historical_data_service import HistoricalDataConfig, HistoricalDataService


def get_historical_data_service(
    client: Annotated[DhanHttpClient, Depends(get_dhan_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HistoricalDataService:
    """
    Construct a HistoricalDataService for the current request.

    Chain: DhanHttpClient → DhanService → DhanHistoricalDataRepository.
    HistoricalDataService itself only depends on the HistoricalDataRepository
    abstraction — see domain/interfaces/historical_data_repository.py.
    """
    repository = DhanHistoricalDataRepository(DhanService(client))
    config = HistoricalDataConfig(
        retry_max_attempts=settings.historical_data_retry_max_attempts,
        retry_base_delay=settings.historical_data_retry_base_delay,
        retry_max_delay=settings.historical_data_retry_max_delay,
    )
    return HistoricalDataService(repository=repository, config=config)


HistoricalDataServiceDep = Annotated[HistoricalDataService, Depends(get_historical_data_service)]
