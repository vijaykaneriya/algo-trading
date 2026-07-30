"""
infrastructure/database/unit_of_work.py

UnitOfWork — one transactional boundary spanning every repository a
single business operation touches (e.g. recording a trade exit needs
TradeRepository AND WalletRepository AND AuditRepository to all commit
together, or none of them). Without this, a crash between "write the
trade" and "write the audit log" leaves the two permanently inconsistent.

Usage:
    async with UnitOfWork(session_factory) as uow:
        trade = await uow.trades.add(TradeModel(...))
        await uow.audit.log_action("TRADE_EXIT", "Trade", str(trade.id))
        # commits both together on clean exit; rolls back both on exception
"""

from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.infrastructure.repositories.audit_repository import AuditRepository
from src.infrastructure.repositories.configuration_repository import ConfigurationRepository
from src.infrastructure.repositories.decision_repository import DecisionRepository
from src.infrastructure.repositories.order_repository import OrderRepository
from src.infrastructure.repositories.position_repository import PositionRepository
from src.infrastructure.repositories.risk_repository import RiskRepository
from src.infrastructure.repositories.signal_repository import SignalRepository
from src.infrastructure.repositories.strategy_repository import StrategyRepository
from src.infrastructure.repositories.strategy_version_repository import StrategyVersionRepository
from src.infrastructure.repositories.trade_repository import TradeRepository
from src.infrastructure.repositories.user_repository import UserRepository
from src.infrastructure.repositories.wallet_repository import WalletRepository


class UnitOfWork:
    """One database transaction, with every repository available on it."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self.session: AsyncSession | None = None
        self.trades: TradeRepository
        self.orders: OrderRepository
        self.positions: PositionRepository
        self.wallet: WalletRepository
        self.signals: SignalRepository
        self.decisions: DecisionRepository
        self.strategies: StrategyRepository
        self.strategy_versions: StrategyVersionRepository
        self.risk: RiskRepository
        self.configuration: ConfigurationRepository
        self.audit: AuditRepository
        self.users: UserRepository

    async def __aenter__(self) -> "UnitOfWork":
        self.session = self._session_factory()
        self.trades = TradeRepository(self.session)
        self.orders = OrderRepository(self.session)
        self.positions = PositionRepository(self.session)
        self.wallet = WalletRepository(self.session)
        self.signals = SignalRepository(self.session)
        self.decisions = DecisionRepository(self.session)
        self.strategies = StrategyRepository(self.session)
        self.strategy_versions = StrategyVersionRepository(self.session)
        self.risk = RiskRepository(self.session)
        self.configuration = ConfigurationRepository(self.session)
        self.audit = AuditRepository(self.session)
        self.users = UserRepository(self.session)
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        assert self.session is not None
        try:
            if exc_type is not None:
                await self.session.rollback()
            else:
                await self.session.commit()
        finally:
            await self.session.close()

    async def commit(self) -> None:
        """Explicit mid-block commit, for callers that want a checkpoint without exiting the `async with`."""
        assert self.session is not None
        await self.session.commit()

    async def rollback(self) -> None:
        assert self.session is not None
        await self.session.rollback()
