"""
tests/unit/test_index_underlying_registry.py

Instrument Selection Framework — the static index underlying catalog.
Pure, no I/O, no fixtures needed.
"""

from src.services.index_underlying_registry import IndexUnderlyingRegistry

_EXPECTED_CODES = {"NIFTY_50", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "BANKEX"}


class TestGetAll:
    def test_returns_all_six_supported_indices(self):
        registry = IndexUnderlyingRegistry()
        codes = {d.code for d in registry.get_all()}
        assert codes == _EXPECTED_CODES

    def test_every_entry_has_a_positive_scrip_and_strike_interval(self):
        registry = IndexUnderlyingRegistry()
        for d in registry.get_all():
            assert d.dhan_scrip > 0
            assert d.strike_interval > 0
            assert d.dhan_segment
            assert d.option_exchange_segment in ("NSE_FNO", "BSE_FNO")

    def test_bse_indices_trade_options_on_bse_fno(self):
        registry = IndexUnderlyingRegistry()
        assert registry.get_by_code("SENSEX").option_exchange_segment == "BSE_FNO"
        assert registry.get_by_code("BANKEX").option_exchange_segment == "BSE_FNO"

    def test_nse_indices_trade_options_on_nse_fno(self):
        registry = IndexUnderlyingRegistry()
        for code in ("NIFTY_50", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"):
            assert registry.get_by_code(code).option_exchange_segment == "NSE_FNO"


class TestGetByCode:
    def test_finds_nifty_50_with_its_verified_dhan_identity(self):
        registry = IndexUnderlyingRegistry()
        nifty = registry.get_by_code("NIFTY_50")
        assert nifty is not None
        assert nifty.dhan_scrip == 13
        assert nifty.dhan_segment == "IDX_I"
        assert nifty.strike_interval == 50.0

    def test_unknown_code_returns_none(self):
        registry = IndexUnderlyingRegistry()
        assert registry.get_by_code("DOES_NOT_EXIST") is None


class TestGetByScrip:
    def test_reverse_lookup_matches_forward_lookup(self):
        registry = IndexUnderlyingRegistry()
        for d in registry.get_all():
            assert registry.get_by_scrip(d.dhan_scrip) is d

    def test_unknown_scrip_returns_none(self):
        registry = IndexUnderlyingRegistry()
        assert registry.get_by_scrip(999999) is None
