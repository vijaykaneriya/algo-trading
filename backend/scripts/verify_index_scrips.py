"""
scripts/verify_index_scrips.py

One-off verification script (not part of the app) — confirms the real
Dhan security_id / segment for each supported index by calling the live
/optionchain/expirylist endpoint and checking for a real, non-empty
expiry list. Run once during Instrument Selection Framework Phase 1,
then delete or leave as a documented verification tool.
"""

import asyncio

from src.core.config import get_settings
from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.instrument_provider import DhanInstrumentProvider

# Candidates to verify — publicly documented Dhan index scrip ids, to be
# confirmed (not trusted) against the live API before use.
CANDIDATES = [
    ("NIFTY_50", 13, "IDX_I"),
    ("BANKNIFTY", 25, "IDX_I"),
    ("FINNIFTY", 27, "IDX_I"),
    ("MIDCPNIFTY", 442, "IDX_I"),
    ("SENSEX", 51, "IDX_I"),
    ("BANKEX", 69, "IDX_I"),
]


async def main() -> None:
    settings = get_settings()
    provider = DhanInstrumentProvider(
        DhanConfig(client_id=settings.dhan_client_id, access_token=settings.dhan_access_token, base_url=settings.dhan_base_url)
    )
    await provider.start()
    try:
        for name, scrip, segment in CANDIDATES:
            try:
                expiries = await provider.get_expiry_list(scrip, segment)
                nearest = min(expiries) if expiries else None
                print(f"{name:12} scrip={scrip:5} segment={segment:6} -> OK, {len(expiries)} expiries, nearest={nearest}")
                if nearest is not None:
                    chain = await provider.get_option_chain(scrip, segment, nearest)
                    strikes = sorted(chain["strikes"].keys())
                    gaps = sorted({round(b - a, 2) for a, b in zip(strikes, strikes[1:])})
                    print(f"{'':12} spot={chain['last_price']:.2f} strikes={len(strikes)} range=[{strikes[0]},{strikes[-1]}] gaps={gaps[:5]}")
            except Exception as exc:
                print(f"{name:12} scrip={scrip:5} segment={segment:6} -> FAILED: {exc}")
    finally:
        await provider.stop()


if __name__ == "__main__":
    asyncio.run(main())
