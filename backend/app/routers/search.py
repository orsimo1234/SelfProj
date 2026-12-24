"""FastAPI router for transit stop and route search."""

from fastapi import APIRouter, HTTPException, Query

from app.models import SearchResponse
from app.services import DatabaseNotInitializedError, search_transit

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=SearchResponse)
def search_stops_and_routes(
    q: str = Query(..., min_length=1, max_length=80, description="Stop name, code, or line number"),
    limit: int = Query(default=15, ge=1, le=30),
) -> SearchResponse:
    """Search stops and routes matching the provided query text."""
    cleaned_q = q.strip()
    if not cleaned_q:
        raise HTTPException(status_code=422, detail="Search query must not be blank.")

    try:
        return search_transit(cleaned_q, limit=limit)
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc
