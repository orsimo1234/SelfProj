"""FastAPI router for viewport-filtered transit stops."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.models import ViewportQuery, ViewportStopsResponse
from app.services import DatabaseNotInitializedError, get_stops_in_viewport

router = APIRouter(prefix="/api", tags=["stops"])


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
