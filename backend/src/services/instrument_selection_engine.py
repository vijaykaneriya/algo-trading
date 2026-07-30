"""
services/instrument_selection_engine.py

InstrumentSelectionEngine — the top-level orchestrator wiring together
ExpiryResolver, OptionChainManager (which itself wraps StrikeCalculator +
InstrumentValidator + InstrumentProvider + InstrumentCache),
WatchlistManager, SubscriptionManager, and UnderlyingPriceProvider into
the full pipeline the spec describes:

    Live Spot Price -> UnderlyingPriceProvider -> ExpiryResolver
    -> StrikeCalculator -> OptionChainManager -> WatchlistManager
    -> SubscriptionManager -> Publish Updated Watchlist

This class does ONLY instrument discovery/selection — it has no
knowledge of signals, risk, or orders, and never will: nothing in this
file imports SignalEngine, RiskManager, TradingEngine, or any broker.
The Strategy Engine (a future consumer) receives instruments by reading
get_watchlist() or subscribing via on_event() — it never learns how ATM
was computed, which expiry was chosen, or anything else about HOW this
watchlist was built. That's the whole point of the interface being just
"here is a list of InstrumentMetadata."

Two-speed refresh, matching the spec exactly:
  - check_spot() is the CHEAP 5-second-cadence check: get current spot
    (via the option-chain cache, so no extra rate-limited call in the
    common case), recompute ATM, compare to the last known ATM/expiry.
  - refresh() is the FULL 30-second-cadence pipeline: resolve expiry,
    rebuild the whole instrument list, diff against the previous
    watchlist, subscribe/unsubscribe, publish events.
  InstrumentMonitor (the background loop) calls check_spot() on the fast
  cadence and escalates to refresh() immediately when it reports a
  change, or on the slow cadence regardless — see that class for the
  scheduling logic itself, kept separate for the same reason TradeMonitor
  (Step 13) is separate from TradeManagementEngine: this class holds the
  domain logic, the Monitor only holds the clock.
"""

from collections.abc import Callable
from datetime import date, datetime, timezone

from loguru import logger

from src.domain.entities.instrument_event import InstrumentEvent, InstrumentEventType
from src.domain.entities.instrument_metadata import InstrumentMetadata
from src.domain.entities.watchlist import WatchlistSnapshot
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.services.expiry_resolver import ExpiryResolver
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_selection_config import InstrumentSelectionConfig
from src.services.option_chain_manager import OptionChainManager
from src.services.strike_calculator import StrikeCalculator
from src.services.subscription_manager import SubscriptionManager
from src.services.underlying_price_provider import UnderlyingPriceProvider
from src.services.watchlist_manager import WatchlistManager

EventCallback = Callable[[InstrumentEvent], None]


class InstrumentSelectionEngine:
    def __init__(
        self,
        provider: InstrumentProvider,
        cache: InstrumentCache,
        option_chain_manager: OptionChainManager,
        watchlist_manager: WatchlistManager,
        subscription_manager: SubscriptionManager,
        price_provider: UnderlyingPriceProvider,
        expiry_resolver: ExpiryResolver,
        config: InstrumentSelectionConfig,
    ) -> None:
        self._provider = provider
        self._cache = cache
        self._option_chain_manager = option_chain_manager
        self._watchlist_manager = watchlist_manager
        self._subscription_manager = subscription_manager
        self._price_provider = price_provider
        self._expiry_resolver = expiry_resolver
        self._config = config
        self._strike_calculator = StrikeCalculator()

        self._current_expiry: date | None = None
        self._current_atm: float | None = None
        self._event_callbacks: list[EventCallback] = []
        self._has_built_once = False

    def on_event(self, callback: EventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_watchlist(self) -> list[InstrumentMetadata]:
        return self._watchlist_manager.current()

    def get_current_atm(self) -> float | None:
        return self._current_atm

    def get_current_expiry(self) -> date | None:
        return self._current_expiry

    async def check_spot(self) -> bool:
        """
        Cheap check: recompute ATM from the freshest available spot price
        (cache-backed, so this rarely hits the rate-limited API in the
        common case) and report whether it — or the resolved expiry —
        changed since the last full refresh. Does NOT rebuild the
        watchlist itself; the caller (InstrumentMonitor) decides whether
        to escalate to refresh() based on the return value.
        """
        expiry = await self._resolve_expiry()
        chain = self._cache.get_option_chain(self._config.underlying_symbol, expiry)
        if chain is None:
            return expiry != self._current_expiry  # no cached price to check ATM against yet

        spot = chain["last_price"]
        self._price_provider.update_price(spot, source="option_chain_cache")
        atm = self._strike_calculator.calculate_atm(spot, self._config.strike_interval)

        expiry_changed = expiry != self._current_expiry
        atm_changed = self._current_atm is not None and atm != self._current_atm and self._config.auto_atm_shift
        return expiry_changed or atm_changed

    async def refresh(self, reason: str = "scheduled") -> WatchlistSnapshot:
        """The full pipeline: resolve expiry -> build instruments -> diff -> subscribe -> publish events."""
        await self._provider.start()  # idempotent — provider owns its own DhanHttpClient, never started elsewhere
        expiry = await self._resolve_expiry()
        expiry_changed = self._expiry_resolver.has_rolled_over(self._current_expiry, expiry)
        if expiry_changed and self._config.auto_expiry_switch:
            logger.info(f"InstrumentSelectionEngine: expiry rolled over {self._current_expiry} -> {expiry}")
            self._cache.invalidate_all()  # old expiry's cached chain is now irrelevant
            self._emit(InstrumentEventType.EXPIRY_CHANGED, {"previous": self._current_expiry, "current": expiry})
        self._current_expiry = expiry

        instruments, spot_price = await self._option_chain_manager.build_instruments(expiry)
        self._price_provider.update_price(spot_price, source="option_chain")

        new_atm = self._strike_calculator.calculate_atm(spot_price, self._config.strike_interval)
        if self._current_atm is not None and new_atm != self._current_atm:
            self._emit(InstrumentEventType.ATM_CHANGED, {"previous": self._current_atm, "current": new_atm})
        self._current_atm = new_atm

        snapshot = self._watchlist_manager.update(instruments, reason=reason)

        if not self._has_built_once:
            self._emit(InstrumentEventType.WATCHLIST_CREATED, {"count": len(instruments)})
            self._has_built_once = True
        elif snapshot.added or snapshot.removed or snapshot.updated:
            self._emit(
                InstrumentEventType.WATCHLIST_UPDATED,
                {"added": len(snapshot.added), "removed": len(snapshot.removed), "updated": len(snapshot.updated)},
            )
        for instrument in snapshot.added:
            self._emit(InstrumentEventType.INSTRUMENT_ADDED, {"trading_symbol": instrument.trading_symbol})
        for instrument in snapshot.removed:
            self._emit(InstrumentEventType.INSTRUMENT_REMOVED, {"trading_symbol": instrument.trading_symbol})

        if snapshot.added or snapshot.removed:
            await self._subscription_manager.apply_diff(snapshot.added, snapshot.removed)
            self._emit(
                InstrumentEventType.SUBSCRIPTION_UPDATED,
                {"subscribed": len(snapshot.added), "unsubscribed": len(snapshot.removed)},
            )

        logger.info(
            f"InstrumentSelectionEngine: refreshed | reason={reason} expiry={expiry} atm={new_atm} "
            f"total={len(instruments)} added={len(snapshot.added)} removed={len(snapshot.removed)}"
        )
        return snapshot

    async def _resolve_expiry(self) -> date:
        expiries = self._cache.get_expiry_list(self._config.underlying_symbol)
        if expiries is None:
            expiries = await self._provider.get_expiry_list(self._config.underlying_scrip, self._config.underlying_segment)
            self._cache.set_expiry_list(self._config.underlying_symbol, expiries)
        return self._expiry_resolver.resolve_current_expiry(expiries, datetime.now(timezone.utc).date())

    def _emit(self, event_type: InstrumentEventType, payload: dict) -> None:
        event = InstrumentEvent(event_type=event_type, payload=payload)
        logger.debug(f"InstrumentSelectionEngine: event {event_type.value} | {payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"InstrumentSelectionEngine: on_event callback error: {exc}")
