"""Shared Pydantic v2 request and response schemas for the Moovit Lite API."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

LanguageCode = Literal["he", "en"]
RequestedDataMode = Literal["static", "live"]
DataSource = Literal["static", "live", "fallback"]


class HealthResponse(BaseModel):
    """Response schema for GET /api/health."""

    status: Literal["ok", "degraded"]
    database: Literal["connected", "not_initialized", "error"]
    stops_count: int


class ClientConfigResponse(BaseModel):
    """Safe client runtime configuration returned by GET /api/config."""

    default_lang: LanguageCode
    default_data_mode: RequestedDataMode
    min_stop_zoom: int
    max_viewport_stops: int
    default_center: list[float]
    default_zoom: int


class StopBase(BaseModel):
    """Normalized transit stop representation."""

    stop_id: str
    stop_code: str | None = None
    stop_name: str
    stop_name_en: str | None = None
    stop_lat: float
    stop_lon: float


class ViewportQuery(BaseModel):
    """Validated bounding-box query parameters for GET /api/stops."""

    min_lat: float = Field(ge=-90.0, le=90.0)
    max_lat: float = Field(ge=-90.0, le=90.0)
    min_lon: float = Field(ge=-180.0, le=180.0)
    max_lon: float = Field(ge=-180.0, le=180.0)
    zoom: int = Field(default=14, ge=0, le=22)
    limit: int = Field(default=150, ge=1, le=150)

    @model_validator(mode="after")
    def validate_bounds(self) -> "ViewportQuery":
        """Ensure bounding-box corners define a positive-area rectangle."""
        if self.min_lat >= self.max_lat:
            raise ValueError("min_lat must be strictly less than max_lat.")
        if self.min_lon >= self.max_lon:
            raise ValueError("min_lon must be strictly less than max_lon.")
        return self


class ViewportStopsResponse(BaseModel):
    """Response schema for GET /api/stops."""

    stops: list[StopBase]
    count: int
    truncated: bool
    zoom_too_low: bool


class RouteSummary(BaseModel):
    """Normalized transit route metadata."""

    route_id: str
    agency_id: str | None = None
    route_short_name: str
    route_long_name: str | None = None
    route_long_name_en: str | None = None
    route_type: int = 3
    route_color: str = "2563EB"


class PlaceResult(BaseModel):
    """Geocoded landmark or address inside the transit corridor."""

    place_id: str
    name: str
    name_en: str | None = None
    address: str | None = None
    lat: float
    lon: float
    source: Literal["landmark", "osm"] = "landmark"


class SearchResponse(BaseModel):
    """Response schema for GET /api/search."""

    stops: list[StopBase]
    routes: list[RouteSummary]
    places: list[PlaceResult] = Field(default_factory=list)


class RouteDirectionDetail(BaseModel):
    """Ordered stops and polyline coordinates for a single route direction."""

    direction_id: int
    headsign: str | None = None
    headsign_en: str | None = None
    polyline: list[list[float]]
    polyline_source: Literal["shape", "stops"]
    stops: list[StopBase]


class RouteDetailResponse(BaseModel):
    """Response schema for GET /api/routes/{route_id}."""

    route: RouteSummary
    polyline: list[list[float]]
    directions: list[RouteDirectionDetail]


class ArrivalItem(BaseModel):
    """Normalized upcoming arrival item shared by static and live providers."""

    route_id: str
    route_short_name: str
    route_color: str = "2563EB"
    trip_id: str
    trip_headsign: str | None = None
    trip_headsign_en: str | None = None
    arrival_time: str
    minutes_until: int
    is_realtime: bool = False


class ArrivalsResult(BaseModel):
    """Normalized stop arrivals payload with data source and fallback metadata."""

    stop: StopBase
    data_source: DataSource
    requested_mode: RequestedDataMode
    fallback_reason: str | None = None
    arrivals: list[ArrivalItem]


ArrivalsResponse = ArrivalsResult


class LegStop(StopBase):
    """Ordered stop along a planned transit leg with scheduled time."""

    arrival_time: str
    departure_time: str
    stop_sequence: int


class TransitLeg(BaseModel):
    """Transit vehicle segment within a planned itinerary."""

    type: Literal["transit"] = "transit"
    route_id: str
    route_short_name: str
    route_color: str = "2563EB"
    trip_id: str
    trip_headsign: str | None = None
    trip_headsign_en: str | None = None
    from_stop: StopBase
    to_stop: StopBase
    departure_time: str
    arrival_time: str
    stops_count: int
    polyline: list[list[float]] = Field(default_factory=list)
    stops: list[LegStop] = Field(default_factory=list)


class WalkLeg(BaseModel):
    """Walking transfer segment between nearby stops."""

    type: Literal["walk"] = "walk"
    from_stop: StopBase
    to_stop: StopBase
    distance_meters: int
    duration_minutes: int


ItineraryLeg = Annotated[TransitLeg | WalkLeg, Field(discriminator="type")]


class Itinerary(BaseModel):
    """Ranked A-to-B itinerary supporting 0 or 1 transfer."""

    transfers: int
    departure_time: str
    arrival_time: str
    total_minutes: int
    legs: list[ItineraryLeg]


class PlanResponse(BaseModel):
    """Response schema for GET /api/plan."""

    origin: StopBase
    destination: StopBase
    itineraries: list[Itinerary]
