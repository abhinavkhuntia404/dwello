from datetime import datetime, timezone
from fastapi import APIRouter

from app.core.config import get_settings
from app.database.session import check_db_health
from app.schemas.health import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Service and database health check")
async def get_health() -> HealthResponse:
    settings = get_settings()
    db_ok, db_status = await check_db_health()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_connected=db_ok,
        database_status=db_status,
        simulation_only=True,
        timestamp_utc=datetime.now(timezone.utc),
    )
