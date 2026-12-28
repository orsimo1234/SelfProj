"""FastAPI router for A-to-B transit trip planning (stops and geocoded places)."""

from fastapi import APIRouter, HTTPException, Query

from app.models import PlanResponse
from app.providers import StopNotFoundError
from app.services import (
    DatabaseNotInitializedError,
    InvalidRoutingEndpointError,
    InvalidRoutingTimeError,
    SameOriginDestinationError,
    plan_trip,
)

router = APIRouter(prefix="/api", tags=["routing"])


@router.get("/plan", response_model=PlanResponse)
def get_trip_plan(
    origin_stop_id: str | None = Query(default=None, max_length=64),
    destination_stop_id: str | None = Query(default=None, max_length=64),
    origin_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    origin_lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    origin_name: str | None = Query(default=None, max_length=120),
    destination_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    destination_lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    destination_name: str | None = Query(default=None, max_length=120),
    departure_time: str | None = Query(default=None, max_length=16, description="HH:MM or HH:MM:SS"),
    date: str | None = Query(default=None, max_length=16, description="YYYY-MM-DD"),
) -> PlanResponse:
    """Return top ranked transit itineraries between stops or geocoded places."""
    try:
        return plan_trip(
            origin_stop_id=origin_stop_id,
            destination_stop_id=destination_stop_id,
            origin_lat=origin_lat,
            origin_lon=origin_lon,
            origin_name=origin_name,
            destination_lat=destination_lat,
            destination_lon=destination_lon,
            destination_name=destination_name,
            departure_time=departure_time,
            date_str=date,
        )
    except (
        SameOriginDestinationError,
        InvalidRoutingTimeError,
        InvalidRoutingEndpointError,
    ) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except StopNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DatabaseNotInitializedError as exc:
        raise HTTPException(
            status_code=503,
            detail="Transit database is not initialized.",
        ) from exc
