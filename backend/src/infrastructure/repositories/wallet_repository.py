"""infrastructure/repositories/wallet_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.account import WalletSnapshotModel
from src.infrastructure.repositories.base_repository import BaseRepository


class WalletRepository(BaseRepository[WalletSnapshotModel]):
    model = WalletSnapshotModel

    async def get_latest(self, mode: str) -> WalletSnapshotModel | None:
        """The most recent snapshot for `mode` — what "load wallet state" on recovery reads."""
        result = await self._session.execute(
            select(WalletSnapshotModel)
            .where(WalletSnapshotModel.mode == mode)
            .order_by(WalletSnapshotModel.snapshot_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_history(self, mode: str, *, limit: int = 200) -> list[WalletSnapshotModel]:
        result = await self._session.execute(
            select(WalletSnapshotModel)
            .where(WalletSnapshotModel.mode == mode)
            .order_by(WalletSnapshotModel.snapshot_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
