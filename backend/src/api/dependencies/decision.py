"""
api/dependencies/decision.py

FastAPI dependency providers for the Decision Engine.

Module-level singleton, same reasoning as every other engine: the
decision cache (current decision, history, cooldown/duplicate state) is
real state that must persist across requests.

candidate_source and context_provider are obtained via the SAME already-
built ScannerEngine/MarketContextEngine singletons Steps 10.6/10.7
wired, through get_scanner_engine()/get_market_context_engine() — read
only via the narrow CandidateSource/MarketContextProvider Protocols
(structural typing), zero changes to either file. broker is the SAME
active IBroker singleton (PaperBroker or DhanBroker, whichever
TRADING_MODE selected) every other step already depends on via
get_broker() — DecisionEngine only ever calls its read-only methods
(get_wallet/get_open_positions/get_orders), never place_order or any
other mutating one.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.broker import get_broker
from src.api.dependencies.context import get_market_context_engine
from src.api.dependencies.scanner import get_scanner_engine
from src.core.config import Settings, get_settings
from src.domain.entities.market_session import MarketSession
from src.domain.interfaces.broker import IBroker
from src.domain.interfaces.candidate_source import CandidateSource
from src.domain.interfaces.market_context_provider import MarketContextProvider
from src.services.confidence_scorer import ConfidenceScorer
from src.services.decision_cache import DecisionCache
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_engine import DecisionEngine
from src.services.decision_pipeline import DecisionPipeline
from src.services.decision_publisher import DecisionPublisher
from src.services.decision_rules.candidate_validity_rule import CandidateValidityRule
from src.services.decision_rules.duplicate_signal_rule import DuplicateSignalRule
from src.services.decision_rules.existing_position_rule import ExistingPositionRule
from src.services.decision_rules.expired_contract_rule import ExpiredContractRule
from src.services.decision_rules.market_context_rule import MarketContextRule
from src.services.decision_rules.stale_data_rule import StaleDataRule
from src.services.decision_validator import DecisionValidator


def _build_config(settings: Settings) -> DecisionConfiguration:
    allowed_sessions = frozenset(
        MarketSession(s.strip()) for s in settings.decision_allowed_sessions.split(",") if s.strip()
    )
    return DecisionConfiguration(
        min_confidence_score=settings.decision_min_confidence_score,
        cooldown_seconds=settings.decision_cooldown_seconds,
        duplicate_window_seconds=settings.decision_duplicate_window_seconds,
        allowed_sessions=allowed_sessions,
        max_pending_decisions=settings.decision_max_pending_decisions,
        stale_data_max_age_seconds=settings.decision_stale_data_max_age_seconds,
        decision_cache_ttl_seconds=settings.decision_cache_ttl_seconds,
        history_max_size=settings.decision_history_max_size,
        weight_strategy_confidence=settings.decision_weight_strategy_confidence,
        weight_scanner_score=settings.decision_weight_scanner_score,
        weight_context_score=settings.decision_weight_context_score,
        weight_data_freshness=settings.decision_weight_data_freshness,
    )


_settings = get_settings()
_config = _build_config(_settings)
_cache = DecisionCache(_config.decision_cache_ttl_seconds, _config.history_max_size)
_validator = DecisionValidator()
_scorer = ConfidenceScorer()
_publisher = DecisionPublisher()

# Rule order matches the spec's pipeline diagram:
# Market Context -> Candidate Validity -> Expired Contract -> Stale Data -> Existing Position -> Duplicate Signal
_pipeline = DecisionPipeline(
    [
        MarketContextRule(),
        CandidateValidityRule(),
        ExpiredContractRule(),
        StaleDataRule(),
        ExistingPositionRule(),
        DuplicateSignalRule(_cache),
    ]
)

_candidate_source: CandidateSource = get_scanner_engine()
_context_provider: MarketContextProvider = get_market_context_engine()
_broker: IBroker = get_broker()

_engine = DecisionEngine(
    candidate_source=_candidate_source,
    context_provider=_context_provider,
    broker=_broker,
    validator=_validator,
    pipeline=_pipeline,
    scorer=_scorer,
    cache=_cache,
    publisher=_publisher,
    config=_config,
)


def get_decision_config() -> DecisionConfiguration:
    return _config


def get_decision_cache() -> DecisionCache:
    return _cache


def get_decision_engine() -> DecisionEngine:
    return _engine


DecisionConfigDep = Annotated[DecisionConfiguration, Depends(get_decision_config)]
DecisionCacheDep = Annotated[DecisionCache, Depends(get_decision_cache)]
DecisionEngineDep = Annotated[DecisionEngine, Depends(get_decision_engine)]
