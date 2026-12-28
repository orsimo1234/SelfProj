"""FastAPI router for transit stop, route, and place/address search."""

from fastapi import APIRouter, HTTPException, Query

from app.models import SearchResponse
from app.services import DatabaseNotInitializedError, search_places, search_transit

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search_stops_and_routes(
    q: str = Query(..., min_length=1, max_length=80, description="Stop, line, place, or address"),
    limit: int = Query(default=15, ge=1, le=30),
) -> SearchResponse:
    """Search stops, routes, and geocoded corridor places/addresses."""
    cleaned_q = q.strip()
    if not cleaned_q:
        raise HTTPException(status_code=422, detail="Search query must not be blank.")

    try:
        result = search_transit(cleaned_q, limit=limit)
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc

    places = await search_places(cleaned_q, limit=min(limit, 6))
    return SearchResponse(stops=result.stops, routes=result.routes, places=places)
