"""
infrastructure/database/models/__init__.py

Importing this package registers every ORM model on Base.metadata — the
single import Alembic's env.py and create-all-tables test helpers need.
"""

from src.infrastructure.database.models.account import RiskEventModel, WalletSnapshotModel
from src.infrastructure.database.models.audit import AuditLogModel, SystemLogModel
from src.infrastructure.database.models.config import (
    ApplicationConfigModel,
    BrokerConfigModel,
    MarketSessionModel,
    TradingSessionModel,
)
from src.infrastructure.database.models.trading import (
    OrderModel,
    PositionModel,
    SignalModel,
    StrategyModel,
    TradeModel,
)
from src.infrastructure.database.models.user import UserModel

__all__ = [
    "StrategyModel",
    "SignalModel",
    "OrderModel",
    "PositionModel",
    "TradeModel",
    "WalletSnapshotModel",
    "RiskEventModel",
    "ApplicationConfigModel",
    "BrokerConfigModel",
    "TradingSessionModel",
    "MarketSessionModel",
    "AuditLogModel",
    "SystemLogModel",
    "UserModel",
]
