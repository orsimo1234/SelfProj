"""FastAPI router for route detail metadata, ordered stops, and polyline geometry."""

from fastapi import APIRouter, HTTPException

from app.models import RouteDetailResponse
from app.services import DatabaseNotInitializedError, RouteNotFoundError, get_route_detail

router = APIRouter(prefix="/api", tags=["routes"])


@router.get("/routes/{route_id}", response_model=RouteDetailResponse)
def read_route_detail(route_id: str) -> RouteDetailResponse:
    """Return metadata, ordered stops by direction, and polyline geometry for a route."""
    try:
        return get_route_detail(route_id)
    except RouteNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"Route '{route_id}' not found.",
        ) from exc
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc
