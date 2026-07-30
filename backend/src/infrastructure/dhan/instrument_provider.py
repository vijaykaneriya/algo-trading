"""
infrastructure/dhan/instrument_provider.py

DhanInstrumentProvider — implements InstrumentProvider against Dhan's
real Option Chain API.

Owns its own DhanHttpClient/DhanService, same reasoning as DhanBroker
(Step 12): InstrumentSelectionEngine is a module-level singleton built at
import time, before the FastAPI lifespan runs, so it can't depend on
app.state.dhan_client. The client is constructed but not started until
start() is called, so building this provider never touches the network
by itself.
"""

from datetime import date, datetime

from loguru import logger

from src.api.v1.schemas.dhan import ExpiryListRequest, OptionChainRequest
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.config import DhanConfig
from src.services.dhan_service import DhanService


class DhanInstrumentProvider(InstrumentProvider):
    """Fetches expiry lists and option chains from Dhan."""

    def __init__(self, config: DhanConfig) -> None:
        self._client = DhanHttpClient(config)
        self._service = DhanService(self._client)
        self._is_started = False

    async def start(self) -> None:
        if self._is_started:
            return
        await self._client.start()
        self._is_started = True
        logger.info("DhanInstrumentProvider: connected")

    async def stop(self) -> None:
        if not self._is_started:
            return
        await self._client.stop()
        self._is_started = False
        logger.info("DhanInstrumentProvider: disconnected")

    async def get_expiry_list(self, underlying_scrip: int, underlying_segment: str) -> list[date]:
        response = await self._service.get_expiry_list(
            ExpiryListRequest(UnderlyingScrip=underlying_scrip, UnderlyingSeg=underlying_segment)
        )
        return [datetime.strptime(d, "%Y-%m-%d").date() for d in response.data]

    async def get_option_chain(self, underlying_scrip: int, underlying_segment: str, expiry: date) -> dict:
        response = await self._service.get_option_chain(
            OptionChainRequest(
                UnderlyingScrip=underlying_scrip,
                UnderlyingSeg=underlying_segment,
                Expiry=expiry.isoformat(),
            )
        )
        strikes: dict[float, dict] = {}
        for strike_str, leg in response.data.oc.items():
            strike_price = float(strike_str)
            strikes[strike_price] = {
                "ce": leg.ce.model_dump() if leg.ce else None,
                "pe": leg.pe.model_dump() if leg.pe else None,
            }
        return {"last_price": response.data.last_price, "strikes": strikes}
