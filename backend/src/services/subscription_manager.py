"""
services/subscription_manager.py

SubscriptionManager — translates a watchlist diff into live WebSocket
subscribe()/unsubscribe() calls on the EXISTING MarketDataService
(Step 8) — never modified, only called through its already-public API.
This is what makes "automatically subscribe new contracts, unsubscribe
removed contracts, never restart the application" true: MarketDataService
already supports adding/removing instruments on a live connection: no
reconnect, no restart, ever required.

If MarketDataService isn't connected, added instruments are left
UNSUBSCRIBED rather than the call failing loudly — the watchlist itself
(the actual deliverable of this whole module) is still correct and
usable even before/without a live feed; subscription is a downstream
consequence, not a precondition of a valid watchlist.
"""

from loguru import logger

from src.domain.entities.instrument_metadata import InstrumentMetadata, SubscriptionStatus
from src.infrastructure.dhan.market_feed.models import Instrument
from src.services.market_data_service import MarketDataService


class SubscriptionManager:
    def __init__(self, market_data_service: MarketDataService | None, mode: str = "ticker") -> None:
        self._market_data_service = market_data_service
        self._mode = mode

    async def apply_diff(self, added: list[InstrumentMetadata], removed: list[InstrumentMetadata]) -> None:
        if not added and not removed:
            return

        if self._market_data_service is None or not self._market_data_service.is_connected:
            logger.warning(
                f"SubscriptionManager: market data feed not connected — "
                f"{len(added)} added / {len(removed)} removed instruments left UNSUBSCRIBED"
            )
            return

        if added:
            await self._market_data_service.subscribe(
                [Instrument(exchange_segment=i.exchange, security_id=i.security_id) for i in added], mode=self._mode
            )
            for instrument in added:
                instrument.subscription_status = SubscriptionStatus.SUBSCRIBED
            logger.info(f"SubscriptionManager: subscribed {len(added)} new instrument(s)")

        if removed:
            await self._market_data_service.unsubscribe(
                [Instrument(exchange_segment=i.exchange, security_id=i.security_id) for i in removed], mode=self._mode
            )
            for instrument in removed:
                instrument.subscription_status = SubscriptionStatus.UNSUBSCRIBED
            logger.info(f"SubscriptionManager: unsubscribed {len(removed)} removed instrument(s)")
