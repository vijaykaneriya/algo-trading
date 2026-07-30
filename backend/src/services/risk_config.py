"""
services/risk_config.py

RiskConfig — shared by TradingEngine (reads defaults when sizing a new
order) and PaperBroker (enforces the limits on every order). Living in
its own module rather than inside either service avoids an artificial
ownership choice between the two — they depend on it equally, built once
from Settings in the DI layer (see api/dependencies/broker.py).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RiskConfig:
    default_quantity: int
    default_stop_loss_percent: float
    default_target_percent: float
    default_trailing_stop_percent: float
    max_daily_loss: float
    max_open_trades: int
    max_risk_per_trade_percent: float
