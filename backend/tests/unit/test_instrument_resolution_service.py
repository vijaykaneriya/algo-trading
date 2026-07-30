"""
tests/unit/test_instrument_resolution_service.py

InstrumentResolutionService — Instrument Selection & Option Resolution
Framework. Real OptionChainManager/StrikeCalculator/StrikeSelector/
ExpirySelector throughout; only the Dhan boundary itself is faked
(FakeInstrumentProvider), matching this codebase's established
"mock only the true external I/O boundary" convention — never mock
OptionChainManager.
"""

from datetime import date, datetime

from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.services.expiry_resolver import ExpiryResolver
from src.services.expiry_selector import ExpirySelector
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_resolution_service import InstrumentResolutionService
from src.services.strike_selector import StrikeSelector

_NIFTY_EXPIRY = date(2026, 7, 30)
_NIFTY_NEXT_EXPIRY = date(2026, 8, 6)
_NIFTY_MONTHLY_EXPIRY = date(2026, 7, 31)
_BANKNIFTY_EXPIRY = date(2026, 7, 28)


def _leg(security_id: int, last_price: float) -> dict:
    return {"security_id": security_id, "last_price": last_price}


def _chain(spot: float, strikes: list[float]) -> dict:
    return {
        "last_price": spot,
        "strikes": {
            strike: {"ce": _leg(int(strike * 10 + 1), 120.0), "pe": _leg(int(strike * 10 + 2), 110.0)}
            for strike in strikes
        },
    }


_NIFTY_STRIKES = [24800.0 + i * 50 for i in range(13)]  # 24800 .. 25400


class FakeInstrumentProvider(InstrumentProvider):
    """Deterministic Dhan stand-in — the only mocked boundary."""

    def __init__(self) -> None:
        self.start_calls = 0
        self._expiries: dict[int, list[date]] = {
            13: [_NIFTY_EXPIRY, _NIFTY_NEXT_EXPIRY, _NIFTY_MONTHLY_EXPIRY],
            25: [_BANKNIFTY_EXPIRY],
        }
        self._chains: dict[tuple[int, date], dict] = {
            (13, _NIFTY_EXPIRY): _chain(25000.0, _NIFTY_STRIKES),
            (13, _NIFTY_NEXT_EXPIRY): _chain(25000.0, _NIFTY_STRIKES),
            (13, _NIFTY_MONTHLY_EXPIRY): _chain(25000.0, _NIFTY_STRIKES),
            (25, _BANKNIFTY_EXPIRY): _chain(56700.0, [56600.0 + i * 100 for i in range(9)]),
        }

    async def start(self) -> None:
        self.start_calls += 1

    async def get_expiry_list(self, underlying_scrip: int, underlying_segment: str) -> list[date]:
        return self._expiries.get(underlying_scrip, [])

    async def get_option_chain(self, underlying_scrip: int, underlying_segment: str, expiry: date) -> dict:
        return self._chains[(underlying_scrip, expiry)]


def _service() -> tuple[InstrumentResolutionService, FakeInstrumentProvider]:
    provider = FakeInstrumentProvider()
    service = InstrumentResolutionService(
        provider=provider,
        cache=InstrumentCache(3600.0, 10.0),
        underlying_registry=IndexUnderlyingRegistry(),
        strike_selector=StrikeSelector(),
        expiry_selector=ExpirySelector(ExpiryResolver()),
        default_monitor_range=3,
        deep_offset_count=5,
    )
    return service, provider


def _market_selection(**overrides) -> dict:
    base = {
        "underlying": "NIFTY_50",
        "trading_instrument": "OPTIONS",
        "option_direction": "SIGNAL_DECIDES",
        "strike_selection": "ATM",
        "expiry_selection": "CURRENT_WEEKLY",
    }
    base.update(overrides)
    return base


class TestOptionsResolution:
    async def test_atm_call_resolves_a_real_contract(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(), SignalType.BUY_CALL, datetime.now())
        assert outcome.failure_reason is None
        assert outcome.skipped_reason is None
        assert outcome.candidate is not None
        assert outcome.candidate.strike == 25000.0
        assert outcome.candidate.option_type == OptionType.CALL
        assert outcome.candidate.expiry == _NIFTY_EXPIRY
        assert outcome.candidate.security_id == str(int(25000.0 * 10 + 1))

    async def test_atm_put_resolves_a_real_contract(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(), SignalType.BUY_PUT, datetime.now())
        assert outcome.candidate.option_type == OptionType.PUT
        assert outcome.candidate.strike == 25000.0

    async def test_strike_offset_resolves_the_correct_real_strike(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(strike_selection="ATM_PLUS_2"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate.strike == 25100.0

    async def test_itm_call_resolves_below_spot(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(strike_selection="ITM"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate.strike == 24950.0

    async def test_custom_offset_resolves_correctly(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(strike_selection="CUSTOM_OFFSET", strike_custom_offset=3), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate.strike == 25150.0

    async def test_next_weekly_resolves_the_second_nearest_expiry(self):
        """Sorted ascending, the 2nd-nearest real date the exchange reports — 7/30 < 7/31 < 8/6,
        so NEXT_WEEKLY is 7/31 here, not the 3rd date. Confirms ExpirySelector's real sort order,
        not an assumption about list-declaration order."""
        service, _ = _service()
        outcome = await service.resolve(_market_selection(expiry_selection="NEXT_WEEKLY"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate.expiry == _NIFTY_MONTHLY_EXPIRY

    async def test_custom_expiry_resolves_the_requested_real_date(self):
        service, _ = _service()
        outcome = await service.resolve(
            _market_selection(expiry_selection="CUSTOM", expiry_custom_date=_NIFTY_MONTHLY_EXPIRY.isoformat()), SignalType.BUY_CALL, datetime.now()
        )
        assert outcome.candidate.expiry == _NIFTY_MONTHLY_EXPIRY

    async def test_different_underlying_resolves_independently_no_hardcoding(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(underlying="BANKNIFTY"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is not None
        assert outcome.candidate.expiry == _BANKNIFTY_EXPIRY
        assert outcome.candidate.strike == 56700.0  # BANKNIFTY's own ATM, interval=100

    async def test_provider_start_is_called(self):
        service, provider = _service()
        await service.resolve(_market_selection(), SignalType.BUY_CALL, datetime.now())
        assert provider.start_calls >= 1


class TestOptionDirectionFilter:
    async def test_call_only_skips_a_put_signal(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(option_direction="CALL_ONLY"), SignalType.BUY_PUT, datetime.now())
        assert outcome.candidate is None
        assert outcome.skipped_reason is not None

    async def test_call_only_still_resolves_a_call_signal(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(option_direction="CALL_ONLY"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is not None
        assert outcome.candidate.option_type == OptionType.CALL

    async def test_put_only_skips_a_call_signal(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(option_direction="PUT_ONLY"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is None
        assert outcome.skipped_reason is not None


class TestUnderlyingAndFutures:
    async def test_underlying_trading_instrument_returns_no_candidate_but_no_failure(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(trading_instrument="UNDERLYING"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is None
        assert outcome.failure_reason is None
        assert outcome.skipped_reason is None
        assert outcome.underlying_code == "NIFTY_50"

    async def test_futures_trading_instrument_fails_honestly(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(trading_instrument="FUTURES"), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is None
        assert outcome.failure_reason is not None
        assert "Futures" in outcome.failure_reason


class TestFailureModes:
    async def test_unknown_underlying_fails(self):
        service, _ = _service()
        outcome = await service.resolve(_market_selection(underlying="DOES_NOT_EXIST"), SignalType.BUY_CALL, datetime.now())
        assert outcome.failure_reason is not None

    async def test_strike_beyond_the_generated_range_fails_honestly(self):
        """custom_offset=20 lands strike 26000 — outside atm +/- monitor_range (6 intervals here),
        so OptionChainManager never even generates that strike, regardless of fixture data."""
        service, _ = _service()
        outcome = await service.resolve(_market_selection(strike_selection="CUSTOM_OFFSET", strike_custom_offset=20), SignalType.BUY_CALL, datetime.now())
        assert outcome.candidate is None
        assert outcome.failure_reason is not None
        assert "No real contract found" in outcome.failure_reason
