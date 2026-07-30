"""
services/instrument_resolution_service.py

InstrumentResolutionService — Enterprise Instrument Selection & Option
Resolution Framework. Turns a strategy's configured market_selection
preference + a live BUY_CALL/BUY_PUT signal into a real, tradable
contract before it reaches the Decision Engine (see
domain/entities/decision.py's DecisionRequest.resolved_candidate and
services/decision_rules/candidate_validity_rule.py for the other half
of this fix).

Resolves ON DEMAND, per signal — deliberately not a new persistent
per-underlying live engine/subscription (that would duplicate what
InstrumentSelectionEngine already does for its one configured
underlying, NIFTY). Instead this calls the same OptionChainManager/
StrikeCalculator/ExpiryResolver building blocks statelessly, lazily
building and caching one OptionChainManager per underlying code it's
actually asked to resolve.

Each cached OptionChainManager gets its OWN InstrumentSelectionConfig,
deliberately distinct from the shared NIFTY watchlist's tuned config —
resolution needs a wide monitor_range and an effectively unbounded
premium filter, since a Deep ITM/OTM or Custom Offset strike can
legitimately sit outside whatever narrow window the Scanner's own
config is tuned for; reusing that config as-is would silently drop
valid contracts.

Reuses the app's single shared DhanInstrumentProvider/InstrumentCache
(api/dependencies/instrument.py) rather than building a second Dhan
client — the option-chain endpoint is genuinely rate-limited (see
instrument_cache.py's own docstring: one unique request per 3 seconds),
so every caller in this process must share the same client/cache.

A per-underlying asyncio.Lock deduplicates concurrent resolutions: if
two signals for the same underlying fire in the same tick, the second
awaits the first's in-flight fetch instead of firing a duplicate
request. (Locked per-underlying, not per (underlying, expiry) — the
expiry is a deterministic function of the same inputs, so this already
serializes the practical concurrent-request risk without the extra
bookkeeping of a second key dimension.)
"""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime

from loguru import logger

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.expiry_selection import ExpirySelectionMode
from src.domain.entities.index_underlying import IndexUnderlyingDefinition
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType
from src.domain.entities.strike_selection import StrikeSelectionMode
from src.domain.interfaces.instrument_provider import InstrumentProvider
from src.services.expiry_selector import ExpirySelector
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_selection_config import InstrumentSelectionConfig
from src.services.instrument_validator import InstrumentValidator
from src.services.option_chain_manager import OptionChainManager
from src.services.strike_calculator import StrikeCalculator
from src.services.strike_selector import StrikeSelector

# CandidateInstrument.scanner_score defaults to 0.0 — correct for a candidate
# that actually failed/was never scored by the Scanner pipeline, but WRONG
# here: a resolved candidate never goes through the Scanner at all, so 0.0
# reads as "worst possible instrument quality" to ConfidenceScorer instead of
# "not applicable." Same "unknown is neutral, not penalized" principle
# ConfidenceScorer already applies to a missing strategy_confidence (see
# confidence_scorer.py's _DEFAULT_STRATEGY_CONFIDENCE) — without this, this
# one factor alone was capping every underlying-resolved strategy's
# confidence near ~46-56, well under decision_min_confidence_score (60.0),
# regardless of signal quality or market conditions.
_NEUTRAL_SCANNER_SCORE = 50.0


@dataclass(frozen=True, slots=True)
class ResolutionOutcome:
    """Exactly one of candidate / skipped_reason / failure_reason is meaningfully set (candidate=None otherwise).
    skipped_reason: a legitimate, non-error outcome the caller should not route further
    (e.g. Option Direction filtered this signal out, or trading_instrument=UNDERLYING —
    see DecisionMonitor for how each is actually handled).
    failure_reason: resolution genuinely could not find/build a real tradable contract."""

    candidate: CandidateInstrument | None = None
    underlying_code: str | None = None
    skipped_reason: str | None = None
    failure_reason: str | None = None


class InstrumentResolutionService:
    def __init__(
        self,
        provider: InstrumentProvider,
        cache: InstrumentCache,
        underlying_registry: IndexUnderlyingRegistry,
        strike_selector: StrikeSelector,
        expiry_selector: ExpirySelector,
        default_monitor_range: int,
        deep_offset_count: int,
    ) -> None:
        self._provider = provider
        self._cache = cache
        self._underlying_registry = underlying_registry
        self._strike_selector = strike_selector
        self._expiry_selector = expiry_selector
        self._default_monitor_range = default_monitor_range
        self._deep_offset_count = deep_offset_count
        self._chain_managers: dict[str, OptionChainManager] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def resolve(self, market_selection: dict, signal_type: SignalType, now: datetime) -> ResolutionOutcome:
        underlying_code = market_selection.get("underlying")
        underlying_def = self._underlying_registry.get_by_code(underlying_code) if underlying_code else None
        if underlying_def is None:
            return ResolutionOutcome(failure_reason=f"Unknown or unconfigured underlying '{underlying_code}'")

        trading_instrument = market_selection.get("trading_instrument")
        if trading_instrument == "UNDERLYING":
            # No option contract involved — the caller (DecisionMonitor) routes this
            # through the is_option_trade=False path, not through resolved_candidate.
            return ResolutionOutcome(underlying_code=underlying_def.code)
        if trading_instrument == "FUTURES":
            return ResolutionOutcome(underlying_code=underlying_def.code, failure_reason="Futures resolution is not implemented yet — select Options")
        if trading_instrument != "OPTIONS":
            return ResolutionOutcome(underlying_code=underlying_def.code, failure_reason=f"Unknown trading instrument '{trading_instrument}'")

        return await self._resolve_option(underlying_def, market_selection, signal_type, now)

    async def _resolve_option(
        self, underlying_def: IndexUnderlyingDefinition, market_selection: dict, signal_type: SignalType, now: datetime
    ) -> ResolutionOutcome:
        option_type = self._resolve_option_direction(market_selection.get("option_direction"), signal_type)
        if option_type is None:
            return ResolutionOutcome(underlying_code=underlying_def.code, skipped_reason=f"Option Direction filtered out a {signal_type.value} signal")

        try:
            strike_mode = StrikeSelectionMode(market_selection["strike_selection"])
            expiry_mode = ExpirySelectionMode(market_selection["expiry_selection"])
        except (KeyError, ValueError) as exc:
            return ResolutionOutcome(underlying_code=underlying_def.code, failure_reason=f"Invalid or missing strike/expiry selection: {exc}")

        custom_offset = market_selection.get("strike_custom_offset")
        custom_expiry_str = market_selection.get("expiry_custom_date")
        custom_expiry = date.fromisoformat(custom_expiry_str) if custom_expiry_str else None

        lock = self._locks.setdefault(underlying_def.code, asyncio.Lock())
        async with lock:
            try:
                await self._provider.start()  # idempotent — connects on first real use
                expiries = self._cache.get_expiry_list(underlying_def.code)
                if expiries is None:
                    expiries = await self._provider.get_expiry_list(underlying_def.dhan_scrip, underlying_def.dhan_segment)
                    self._cache.set_expiry_list(underlying_def.code, expiries)
                expiry = self._expiry_selector.resolve(expiries, now.date(), expiry_mode, custom_expiry)
                manager = self._chain_manager_for(underlying_def)
                instruments, spot = await manager.build_instruments(expiry)
            except Exception as exc:
                logger.error(f"InstrumentResolutionService: resolution failed for {underlying_def.code}: {exc}")
                return ResolutionOutcome(underlying_code=underlying_def.code, failure_reason=str(exc))

        atm = StrikeCalculator().calculate_atm(spot, underlying_def.strike_interval)
        target_strike = self._strike_selector.calculate_target_strike(
            atm, underlying_def.strike_interval, strike_mode, option_type, self._deep_offset_count, custom_offset
        )

        match = next((i for i in instruments if i.strike == target_strike and i.option_type == option_type), None)
        if match is None:
            return ResolutionOutcome(
                underlying_code=underlying_def.code,
                failure_reason=(
                    f"No real contract found for {underlying_def.code} strike={target_strike:g} "
                    f"{option_type.value} expiry={expiry.isoformat()}"
                ),
            )

        candidate = CandidateInstrument(
            trading_symbol=match.trading_symbol,
            security_id=match.security_id,
            strike=match.strike,
            option_type=match.option_type,
            expiry=match.expiry,
            status=match.status,
            ltp=match.last_price,
            volume=None,
            bid=None,
            ask=None,
            validation_status=ValidationStatus.ACCEPTED,
            timestamp=now,
            scanner_score=_NEUTRAL_SCANNER_SCORE,
            exchange_segment=underlying_def.option_exchange_segment,
        )
        return ResolutionOutcome(candidate=candidate, underlying_code=underlying_def.code)

    def _resolve_option_direction(self, option_direction: str | None, signal_type: SignalType) -> OptionType | None:
        """SIGNAL_DECIDES follows the strategy's own computed direction; CALL_ONLY/PUT_ONLY are
        a filter — a signal that doesn't match the configured direction is skipped, never
        redirected, so a strategy's own entry logic is never silently contradicted."""
        direction = option_direction or "SIGNAL_DECIDES"
        if direction == "SIGNAL_DECIDES":
            if signal_type == SignalType.BUY_CALL:
                return OptionType.CALL
            if signal_type == SignalType.BUY_PUT:
                return OptionType.PUT
            return None
        if direction == "CALL_ONLY":
            return OptionType.CALL if signal_type == SignalType.BUY_CALL else None
        if direction == "PUT_ONLY":
            return OptionType.PUT if signal_type == SignalType.BUY_PUT else None
        return None

    def _chain_manager_for(self, underlying_def: IndexUnderlyingDefinition) -> OptionChainManager:
        if underlying_def.code not in self._chain_managers:
            config = InstrumentSelectionConfig(
                underlying_symbol=underlying_def.code,
                underlying_scrip=underlying_def.dhan_scrip,
                underlying_segment=underlying_def.dhan_segment,
                option_exchange_segment=underlying_def.option_exchange_segment,
                strike_interval=underlying_def.strike_interval,
                monitor_range=max(self._default_monitor_range, self._deep_offset_count + 1),
                enable_ce=True,
                enable_pe=True,
                default_lot_size=1,  # display-only for resolution's own purposes — the real lot size lives with the broker/order layer
                default_tick_size=0.05,
                watchlist_refresh_interval_seconds=0.0,  # unused — this config never drives a background loop
                spot_refresh_interval_seconds=0.0,
                max_instruments=10_000,  # effectively unbounded — resolution must never trim away the strike StrikeSelector computed
                min_premium=0.0,
                max_premium=float("inf"),
                auto_expiry_switch=False,
                auto_atm_shift=False,
                expiry_cache_ttl_seconds=0.0,  # unused — this instance never constructs its own InstrumentCache, it reuses the shared one
                option_chain_cache_ttl_seconds=0.0,
            )
            self._chain_managers[underlying_def.code] = OptionChainManager(
                self._provider, self._cache, StrikeCalculator(), InstrumentValidator(), config
            )
        return self._chain_managers[underlying_def.code]
