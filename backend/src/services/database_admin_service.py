"""
services/database_admin_service.py

DatabaseAdminService — operational database concerns: health checks,
PostgreSQL backup/restore via pg_dump/psql, and aggregate statistics.
Kept separate from PersistenceService (which only ever records/reads
business trading data) since these are infrastructure operations.

backup()/restore() require a real PostgreSQL database and the pg_dump/
psql client binaries on PATH — they raise a clear ValueError against any
other dialect rather than attempting something that can't work, and
restore() only ever reads files from within its own backup directory
(no path traversal via a crafted filename).
"""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from src.services.persistence_service import PersistenceService


class DatabaseAdminService:
    def __init__(self, engine: AsyncEngine, database_url: str, persistence: PersistenceService, backup_dir: Path) -> None:
        self._engine = engine
        self._database_url = database_url
        self._persistence = persistence
        self._backup_dir = backup_dir
        self._backup_dir.mkdir(parents=True, exist_ok=True)

    async def health_check(self) -> dict:
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return {"healthy": True, "dialect": self._engine.dialect.name}
        except Exception as exc:
            logger.error(f"DatabaseAdminService: health check failed: {exc}")
            return {"healthy": False, "dialect": self._engine.dialect.name, "error": str(exc)}

    async def statistics(self) -> dict:
        return await self._persistence.get_statistics()

    async def backup(self) -> dict:
        self._require_postgres("Backup")
        parsed = urlparse(self._database_url.replace("+asyncpg", ""))
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_file = self._backup_dir / f"backup_{timestamp}.sql"

        cmd = [
            "pg_dump", "-h", parsed.hostname or "localhost", "-p", str(parsed.port or 5432),
            "-U", parsed.username or "postgres", "-d", parsed.path.lstrip("/"), "-f", str(backup_file),
        ]
        returncode, stderr = await self._run(cmd, parsed.password or "")
        if returncode != 0:
            raise RuntimeError(f"pg_dump failed: {stderr}")

        size = backup_file.stat().st_size
        logger.info(f"DatabaseAdminService: backup created | file={backup_file} size={size}")
        return {"file": backup_file.name, "size_bytes": size, "created_at": timestamp}

    async def restore(self, backup_filename: str) -> dict:
        self._require_postgres("Restore")
        backup_file = (self._backup_dir / backup_filename).resolve()
        if self._backup_dir.resolve() not in backup_file.parents or not backup_file.exists():
            raise ValueError(f"Backup file not found: {backup_filename}")

        parsed = urlparse(self._database_url.replace("+asyncpg", ""))
        cmd = [
            "psql", "-h", parsed.hostname or "localhost", "-p", str(parsed.port or 5432),
            "-U", parsed.username or "postgres", "-d", parsed.path.lstrip("/"), "-f", str(backup_file),
        ]
        returncode, stderr = await self._run(cmd, parsed.password or "")
        if returncode != 0:
            raise RuntimeError(f"psql restore failed: {stderr}")

        logger.warning(f"DatabaseAdminService: RESTORE completed from {backup_file.name} — existing data may have been overwritten")
        return {"file": backup_file.name, "restored_at": datetime.now(timezone.utc).isoformat()}

    def _require_postgres(self, operation: str) -> None:
        if self._engine.dialect.name != "postgresql":
            raise ValueError(f"{operation} requires a PostgreSQL database (current dialect: {self._engine.dialect.name})")

    @staticmethod
    async def _run(cmd: list[str], pg_password: str) -> tuple[int, str]:
        process = await asyncio.create_subprocess_exec(
            *cmd, env={"PGPASSWORD": pg_password}, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await process.communicate()
        return process.returncode or 0, stderr.decode(errors="replace")
