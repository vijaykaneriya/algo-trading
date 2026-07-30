"""
services/index_underlying_registry.py

IndexUnderlyingRegistry — the static catalog of index underlyings the
Instrument Selection & Option Resolution Framework supports this round
(Enterprise Instrument Selection Framework — indices only; equities are
a deferred, separate round, see that step's plan). A plain in-memory
list, not a database table: this is a fixed set of exchange-defined
identities (Dhan scrip ids), not operator-editable data, matching how
NIFTY's own three facts already lived as three flat Settings fields
before this step. Adding a 7th index later is a one-line addition here,
not a migration or a frontend change — the API route below serves this
list, so the UI never hardcodes it.
"""

from src.domain.entities.index_underlying import IndexUnderlyingDefinition

_INDEX_UNDERLYINGS: tuple[IndexUnderlyingDefinition, ...] = (
    IndexUnderlyingDefinition(code="NIFTY_50", display_name="NIFTY 50", dhan_scrip=13, dhan_segment="IDX_I", strike_interval=50.0, option_exchange_segment="NSE_FNO"),
    IndexUnderlyingDefinition(code="BANKNIFTY", display_name="BANK NIFTY", dhan_scrip=25, dhan_segment="IDX_I", strike_interval=100.0, option_exchange_segment="NSE_FNO"),
    IndexUnderlyingDefinition(code="FINNIFTY", display_name="NIFTY FIN SERVICE", dhan_scrip=27, dhan_segment="IDX_I", strike_interval=50.0, option_exchange_segment="NSE_FNO"),
    IndexUnderlyingDefinition(code="MIDCPNIFTY", display_name="NIFTY MIDCAP SELECT", dhan_scrip=442, dhan_segment="IDX_I", strike_interval=25.0, option_exchange_segment="NSE_FNO"),
    IndexUnderlyingDefinition(code="SENSEX", display_name="SENSEX", dhan_scrip=51, dhan_segment="IDX_I", strike_interval=100.0, option_exchange_segment="BSE_FNO"),
    IndexUnderlyingDefinition(code="BANKEX", display_name="BANKEX", dhan_scrip=69, dhan_segment="IDX_I", strike_interval=100.0, option_exchange_segment="BSE_FNO"),
)

_BY_CODE: dict[str, IndexUnderlyingDefinition] = {d.code: d for d in _INDEX_UNDERLYINGS}
_BY_SCRIP: dict[int, IndexUnderlyingDefinition] = {d.dhan_scrip: d for d in _INDEX_UNDERLYINGS}


class IndexUnderlyingRegistry:
    """Pure, no I/O — a lookup over the static catalog above."""

    def get_all(self) -> list[IndexUnderlyingDefinition]:
        return list(_INDEX_UNDERLYINGS)

    def get_by_code(self, code: str) -> IndexUnderlyingDefinition | None:
        return _BY_CODE.get(code)

    def get_by_scrip(self, scrip: int) -> IndexUnderlyingDefinition | None:
        """Reverse lookup — backward compatibility: an old-style market_selection.symbol
        (a raw Dhan security_id string, e.g. "13") maps back to its underlying code."""
        return _BY_SCRIP.get(scrip)
