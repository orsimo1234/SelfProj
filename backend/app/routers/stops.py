"""FastAPI router for viewport-filtered transit stops and stop arrivals."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models import ArrivalsResponse, RequestedDataMode, ViewportQuery, ViewportStopsResponse
from app.providers import (
    LiveStrideProvider,
    ProviderManager,
    StaticSQLiteProvider,
    StopNotFoundError,
)
from app.services import DatabaseNotInitializedError, get_stops_in_viewport

router = APIRouter(prefix="/api", tags=["stops"])


def get_provider_manager() -> ProviderManager:
    """Return configured ProviderManager with LiveStrideProvider and static fallback."""
    return ProviderManager(
        static_provider=StaticSQLiteProvider(),
        live_provider=LiveStrideProvider(),
    )


def _parse_reference_datetime(at: str | None) -> datetime:
    if at is None:
        return datetime.now()
    normalized = at.strip()
    if not normalized:
        raise ValueError("Empty datetime string.")
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    return datetime.fromisoformat(normalized)


@router.get("/stops", response_model=ViewportStopsResponse)
def list_viewport_stops(query: Annotated[ViewportQuery, Query()]) -> ViewportStopsResponse:
    """Return stops inside the requested map bounding box up to the configured marker cap."""
    try:
        return get_stops_in_viewport(query)
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc


@router.get("/stops/{stop_id}/arrivals", response_model=ArrivalsResponse)
async def get_stop_arrivals(
    stop_id: str,
    mode: RequestedDataMode = Query(default="static"),
    at: str | None = Query(default=None, max_length=40, description="Optional ISO datetime override"),
    limit: int = Query(default=10, ge=1, le=50),
    manager: ProviderManager = Depends(get_provider_manager),
) -> ArrivalsResponse:
    """Return upcoming arrivals for a stop using the active data mode strategy."""
    try:
        now_dt = _parse_reference_datetime(at)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid ISO datetime for 'at'.",
        ) from exc

    try:
        return await manager.get_stop_arrivals(
            stop_id=stop_id,
            now_dt=now_dt,
            mode=mode,
            limit=limit,
        )
    except StopNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"Stop '{stop_id}' not found.",
        ) from exc
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc
