"""Health check endpoints."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from detto import db

router = APIRouter(tags=["health"])

# The Alembic revision this code expects. /readyz refuses any other, so a deploy
# that is ahead of its migration never takes traffic it would mishandle.
SCHEMA_REVISION = "0001"


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@router.get("/readyz", response_model=None)
async def readyz() -> dict[str, str] | JSONResponse:
    """Readiness probe: the database answers and is at SCHEMA_REVISION."""
    try:
        async with db.async_session() as session:
            revision = await session.scalar(
                text("SELECT version_num FROM alembic_version")
            )
    except Exception:
        return JSONResponse(
            {"status": "not ready", "database": "unreachable"}, status_code=503
        )
    if revision != SCHEMA_REVISION:
        return JSONResponse(
            {"status": "not ready", "database": "schema incompatible"},
            status_code=503,
        )
    return {"status": "ready"}
