"""
services/option_chain_manager.py

OptionChainManager — turns one (expiry) into a validated list of
InstrumentMetadata: fetch (through the cache) -> compute ATM -> generate
nearby strikes -> build CE/PE contracts -> validate -> filter by premium
-> cap at max_instruments.

When trimming to max_instruments, keeps the strikes CLOSEST to ATM first
rather than truncating in strike order — a plain "keep the first N" would
asymmetrically favor low strikes over high ones whenever ATM sits in the
middle of the configured range, which has nothing to do with relevance.
"""

from datetime import date, datetime, timezone

from loguru import logger

from src.domain.entities.instrument_metadata import InstrumentMetadata, InstrumentStatus, SubscriptionStatus
from src.domain.entities.position import OptionType
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_selection_config import InstrumentSelectionConfig
from src.services.instrument_validator import InstrumentValidator
from src.services.strike_calculator import StrikeCalculator


class OptionChainManager:
    def __init__(
        self,
        provider: InstrumentProvider,
        cache: InstrumentCache,
        strike_calculator: StrikeCalculator,
        validator: InstrumentValidator,
        config: InstrumentSelectionConfig,
    ) -> None:
        self._provider = provider
        self._cache = cache
        self._strike_calculator = strike_calculator
        self._validator = validator
        self._config = config

    async def build_instruments(self, expiry: date) -> tuple[list[InstrumentMetadata], float]:
        """Returns (validated instruments, underlying spot price) for one expiry."""
        chain = self._cache.get_option_chain(self._config.underlying_symbol, expiry)
        if chain is None:
            chain = await self._provider.get_option_chain(
                self._config.underlying_scrip, self._config.underlying_segment, expiry
            )
            self._cache.set_option_chain(self._config.underlying_symbol, expiry, chain)

        spot_price = chain["last_price"]
        atm_strike = self._strike_calculator.calculate_atm(spot_price, self._config.strike_interval)
        strikes = self._strike_calculator.generate_strikes(
            atm_strike, self._config.strike_interval, self._config.monitor_range
        )

        instruments: list[InstrumentMetadata] = []
        seen_keys: set[str] = set()
        for strike in strikes:
            strike_data = chain["strikes"].get(strike)
            if strike_data is None:
                logger.debug(f"OptionChainManager: exchange has no data for strike {strike}, skipping")
                continue
            for option_type, leg_key in ((OptionType.CALL, "ce"), (OptionType.PUT, "pe")):
                if option_type is OptionType.CALL and not self._config.enable_ce:
                    continue
                if option_type is OptionType.PUT and not self._config.enable_pe:
                    continue
                leg = strike_data.get(leg_key)
                if leg is None:
                    continue

                instrument = self._build_instrument(strike, option_type, leg, expiry)
                error = self._validator.validate(instrument, expiry, seen_keys)
                if error is not None:
                    logger.debug(f"OptionChainManager: rejected {instrument.trading_symbol}: {error}")
                    continue
                if not self._passes_premium_filter(instrument):
                    logger.debug(
                        f"OptionChainManager: {instrument.trading_symbol} premium {instrument.last_price} "
                        f"outside [{self._config.min_premium}, {self._config.max_premium}]"
                    )
                    continue

                seen_keys.add(instrument.key)
                instruments.append(instrument)

        if len(instruments) > self._config.max_instruments:
            instruments.sort(key=lambda i: abs(i.strike - atm_strike))
            instruments = instruments[: self._config.max_instruments]

        return instruments, spot_price

    def _build_instrument(self, strike: float, option_type: OptionType, leg: dict, expiry: date) -> InstrumentMetadata:
        trading_symbol = f"{self._config.underlying_symbol}-{expiry.isoformat()}-{strike:g}-{option_type.value}"
        return InstrumentMetadata(
            exchange=self._config.option_exchange_segment,
            underlying=self._config.underlying_symbol,
            expiry=expiry,
            strike=strike,
            option_type=option_type,
            trading_symbol=trading_symbol,
            security_id=str(leg["security_id"]),
            lot_size=self._config.default_lot_size,
            tick_size=self._config.default_tick_size,
            instrument_token=None,
            status=InstrumentStatus.ACTIVE,
            subscription_status=SubscriptionStatus.UNSUBSCRIBED,
            last_updated=datetime.now(timezone.utc),
            last_price=leg.get("last_price"),
        )

    def _passes_premium_filter(self, instrument: InstrumentMetadata) -> bool:
        if instrument.last_price is None:
            return True  # nothing to filter on — don't silently drop a contract for missing optional data
        return self._config.min_premium <= instrument.last_price <= self._config.max_premium
