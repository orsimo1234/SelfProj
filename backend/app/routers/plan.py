"""FastAPI router for A-to-B transit trip planning."""

from fastapi import APIRouter, HTTPException, Query

from app.models import PlanResponse
from app.providers import StopNotFoundError
from app.services import (
    DatabaseNotInitializedError,
    InvalidRoutingTimeError,
    SameOriginDestinationError,
    plan_trip,
)

router = APIRouter(prefix="/api", tags=["routing"])


@router.get("/plan", response_model=PlanResponse)
def get_trip_plan(
    origin_stop_id: str = Query(..., min_length=1),
    destination_stop_id: str = Query(..., min_length=1),
    departure_time: str | None = Query(default=None, description="HH:MM or HH:MM:SS"),
    date: str | None = Query(default=None, description="YYYY-MM-DD"),
) -> PlanResponse:
    """Return top ranked transit itineraries between origin and destination stops."""
    try:
        return plan_trip(
            origin_stop_id=origin_stop_id,
            destination_stop_id=destination_stop_id,
            departure_time=departure_time,
            date_str=date,
        )
    except (SameOriginDestinationError, InvalidRoutingTimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except StopNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc
