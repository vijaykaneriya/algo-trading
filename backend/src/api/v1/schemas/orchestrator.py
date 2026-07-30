"""
api/v1/schemas/orchestrator.py

Pydantic v2 schemas for the Trading Orchestrator API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.orchestrator_state import OrchestratorState
from src.domain.entities.trading_session import TradingSessionState
from src.services.trading_orchestrator import HealthReport


class OrchestratorStatusResponse(BaseModel):
    state: OrchestratorState
    session_state: TradingSessionState | None
    trading_enabled: bool


class HealthResponse(BaseModel):
    healthy: bool
    broker_connected: bool | None
    market_data_connected: bool | None
    database_healthy: bool
    monitors: dict[str, bool]
    checked_at: datetime

    @classmethod
    def from_domain(cls, report: HealthReport) -> "HealthResponse":
        return cls(
            healthy=report.healthy,
            broker_connected=report.broker_connected,
            market_data_connected=report.market_data_connected,
            database_healthy=report.database_healthy,
            monitors=report.monitors,
            checked_at=report.checked_at,
        )


class SessionResponse(BaseModel):
    session_state: TradingSessionState | None
    allows_new_entries: bool


class MetricsResponse(BaseModel):
    startup_time_seconds: float | None
    recovery_time_seconds: float | None
    last_health_check_at: str | None
    events_routed: int
    orders_auto_submitted: int
    health_check_failures: int
    orders_processed: int
    trades_managed: int


class RecoverResponse(BaseModel):
    adopted_positions: list[str]
    closed_externally: list[str]
    mode: str
    last_known_wallet_net_worth: float | None
    note: str
