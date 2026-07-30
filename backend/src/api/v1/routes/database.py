"""
api/v1/routes/database.py

Database administration + history/audit endpoints.

GET /db/health, POST /db/backup, POST /db/restore, GET /db/statistics,
GET /audit/logs, GET /signals/history, GET /orders/history,
GET /positions/history — all registered in app.py.

Every handler depends on a service (DatabaseAdminServiceDep,
PersistenceServiceDep, AuditServiceDep) — never a repository, never a
raw session. That's "no controller accesses repositories directly."
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.database import AuditServiceDep, DatabaseAdminServiceDep, PersistenceServiceDep
from src.api.v1.schemas.database import (
    AuditLogResponse,
    BackupResponse,
    HealthResponse,
    OrderHistoryResponse,
    PositionHistoryResponse,
    RestoreRequest,
    RestoreResponse,
    SignalHistoryResponse,
    StatisticsResponse,
    TradeHistoryResponse,
)

db_router = APIRouter(prefix="/db", tags=["Database Administration"])
history_router = APIRouter(tags=["Persisted History"])


@db_router.get("/health", response_model=HealthResponse, summary="Check database connectivity")
async def db_health(db_admin: DatabaseAdminServiceDep) -> HealthResponse:
    return HealthResponse(**await db_admin.health_check())


@db_router.get("/statistics", response_model=StatisticsResponse, summary="Get row counts across all persisted tables")
async def db_statistics(db_admin: DatabaseAdminServiceDep) -> StatisticsResponse:
    return StatisticsResponse(**await db_admin.statistics())


@db_router.post(
    "/backup",
    response_model=BackupResponse,
    summary="Create a PostgreSQL backup via pg_dump",
    description="PostgreSQL only — returns 400 against any other database dialect.",
)
async def db_backup(db_admin: DatabaseAdminServiceDep) -> BackupResponse | JSONResponse:
    try:
        return BackupResponse(**await db_admin.backup())
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    except RuntimeError as exc:
        return JSONResponse(status_code=502, content={"error": str(exc)})


@db_router.post(
    "/restore",
    response_model=RestoreResponse,
    summary="Restore from a previously created backup via psql",
    description="PostgreSQL only. Destructive — existing data may be overwritten. `filename` must reference a file already inside the backup directory.",
)
async def db_restore(request: RestoreRequest, db_admin: DatabaseAdminServiceDep) -> RestoreResponse | JSONResponse:
    try:
        return RestoreResponse(**await db_admin.restore(request.filename))
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    except RuntimeError as exc:
        return JSONResponse(status_code=502, content={"error": str(exc)})


audit_router = APIRouter(prefix="/audit", tags=["Audit"])


@audit_router.get("/logs", response_model=list[AuditLogResponse], summary="Get the audit log trail")
async def get_audit_logs(
    audit: AuditServiceDep, action: str | None = None, entity_type: str | None = None, limit: int = 100
) -> list[AuditLogResponse]:
    logs = await audit.get_logs(action=action, entity_type=entity_type, limit=limit)
    return [AuditLogResponse.from_model(row) for row in logs]


@history_router.get("/signals/history", response_model=list[SignalHistoryResponse], summary="Get persisted signal history")
async def get_signal_history(
    persistence: PersistenceServiceDep, symbol: str | None = None, limit: int = 100
) -> list[SignalHistoryResponse]:
    rows = await persistence.get_signal_history(symbol=symbol, limit=limit)
    return [SignalHistoryResponse.from_model(row) for row in rows]


@history_router.get("/orders/history", response_model=list[OrderHistoryResponse], summary="Get persisted order history")
async def get_order_history(
    persistence: PersistenceServiceDep, symbol: str | None = None, limit: int = 100
) -> list[OrderHistoryResponse]:
    rows = await persistence.get_order_history(symbol=symbol, limit=limit)
    return [OrderHistoryResponse.from_model(row) for row in rows]


@history_router.get("/positions/history", response_model=list[PositionHistoryResponse], summary="Get persisted position history")
async def get_position_history(
    persistence: PersistenceServiceDep, symbol: str | None = None, limit: int = 100
) -> list[PositionHistoryResponse]:
    rows = await persistence.get_position_history(symbol=symbol, limit=limit)
    return [PositionHistoryResponse.from_model(row) for row in rows]


@history_router.get("/trades/history", response_model=list[TradeHistoryResponse], summary="Get persisted trade history")
async def get_trade_history(
    persistence: PersistenceServiceDep, symbol: str | None = None, limit: int = 100
) -> list[TradeHistoryResponse]:
    rows = await persistence.get_trade_history(symbol=symbol, limit=limit)
    return [TradeHistoryResponse.from_model(row) for row in rows]
