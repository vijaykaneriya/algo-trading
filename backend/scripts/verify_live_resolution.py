"""
scripts/verify_live_resolution.py

One-off live verification — Instrument Selection & Option Resolution
Framework. Exercises the REAL InstrumentResolutionService (real
DhanInstrumentProvider, real live Dhan API) for a NIFTY_50 Options
resolution, confirming it returns a real, currently-tradable contract —
complements test_e2e_instrument_resolution.py's fake-provider proof with
one live-data check. Run once during Phase 6 verification.
"""

import asyncio
from datetime import UTC, datetime

from src.core.config import get_settings
from src.domain.entities.signal import SignalType
from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.instrument_provider import DhanInstrumentProvider
from src.services.expiry_resolver import ExpiryResolver
from src.services.expiry_selector import ExpirySelector
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_resolution_service import InstrumentResolutionService
from src.services.strike_selector import StrikeSelector


async def main() -> None:
    settings = get_settings()
    provider = DhanInstrumentProvider(
        DhanConfig(client_id=settings.dhan_client_id, access_token=settings.dhan_access_token, base_url=settings.dhan_base_url)
    )
    service = InstrumentResolutionService(
        provider=provider, cache=InstrumentCache(3600.0, 10.0), underlying_registry=IndexUnderlyingRegistry(),
        strike_selector=StrikeSelector(), expiry_selector=ExpirySelector(ExpiryResolver()),
        default_monitor_range=settings.instrument_monitor_range, deep_offset_count=settings.instrument_deep_itm_otm_strike_count,
    )

    market_selection = {
        "underlying": "NIFTY_50", "trading_instrument": "OPTIONS",
        "option_direction": "SIGNAL_DECIDES", "strike_selection": "ATM", "expiry_selection": "CURRENT_WEEKLY",
    }
    outcome = await service.resolve(market_selection, SignalType.BUY_CALL, datetime.now(UTC))
    if outcome.candidate is None:
        print(f"FAILED: {outcome.failure_reason or outcome.skipped_reason}")
        return
    c = outcome.candidate
    print(f"OK: resolved real live contract -> trading_symbol={c.trading_symbol} security_id={c.security_id} strike={c.strike} expiry={c.expiry} option_type={c.option_type.value} ltp={c.ltp}")


if __name__ == "__main__":
    asyncio.run(main())
