"""A-to-B transit routing service (0-transfer direct trips; 1-transfer added in Commit 10)."""

from datetime import date, datetime
from pathlib import Path
import re
import sqlite3

from app.db import db_session, get_active_service_ids, resolve_db_path
from app.models import Itinerary, PlanResponse, StopBase, TransitLeg
from app.providers.base import StopNotFoundError
from app.services.transit_queries import DatabaseNotInitializedError

_TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")


class SameOriginDestinationError(Exception):
    """Raised when origin_stop_id and destination_stop_id are identical."""


class InvalidRoutingTimeError(Exception):
    """Raised when departure_time or date query parameters cannot be parsed."""


def _row_to_stop(row: sqlite3.Row) -> StopBase:
    return StopBase(
        stop_id=str(row["stop_id"]),
        stop_code=row["stop_code"],
        stop_name=str(row["stop_name"]),
        stop_name_en=row["stop_name_en"],
        stop_lat=float(row["stop_lat"]),
        stop_lon=float(row["stop_lon"]),
    )


def parse_departure_time(departure_time: str | None, now_dt: datetime) -> int:
    """Parse HH:MM (or HH:MM:SS) into seconds since midnight; defaults to now_dt."""
    if departure_time is None:
        return now_dt.hour * 3600 + now_dt.minute * 60 + now_dt.second

    cleaned = departure_time.strip()
    match = _TIME_PATTERN.match(cleaned)
    if not match:
        raise InvalidRoutingTimeError(
            f"Invalid departure_time '{departure_time}'. Expected HH:MM or HH:MM:SS."
        )

    hours = int(match.group(1))
    minutes = int(match.group(2))
    seconds = int(match.group(3) or "0")
    if hours > 23 or minutes > 59 or seconds > 59:
        raise InvalidRoutingTimeError(
            f"Out-of-range departure_time '{departure_time}'. Expected 00:00–23:59."
        )

    return hours * 3600 + minutes * 60 + seconds


def parse_service_date(date_str: str | None, now_dt: datetime) -> date:
    """Parse YYYY-MM-DD into a calendar date; defaults to now_dt.date()."""
    if date_str is None:
        return now_dt.date()

    cleaned = date_str.strip()
    try:
        return datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise InvalidRoutingTimeError(
            f"Invalid date '{date_str}'. Expected YYYY-MM-DD."
        ) from exc


def find_direct_itineraries(
    conn: sqlite3.Connection,
    origin: StopBase,
    destination: StopBase,
    active_service_ids: list[str],
    departure_seconds: int,
) -> list[tuple[int, str, Itinerary]]:
    """Find all 0-transfer direct trips from origin to destination on active services."""
    if not active_service_ids:
        return []

    placeholders = ", ".join("?" for _ in active_service_ids)
    rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_orig.departure_time AS dep_time,
               st_orig.departure_seconds AS dep_sec,
               st_orig.stop_sequence AS orig_seq,
               st_dest.arrival_time AS arr_time,
               st_dest.arrival_seconds AS arr_sec,
               st_dest.stop_sequence AS dest_seq
        FROM stop_times st_orig
        JOIN stop_times st_dest
          ON st_dest.trip_id = st_orig.trip_id
         AND st_dest.stop_sequence > st_orig.stop_sequence
        JOIN trips t ON t.trip_id = st_orig.trip_id
        JOIN routes r ON r.route_id = t.route_id
        WHERE st_orig.stop_id = ?
          AND st_dest.stop_id = ?
          AND st_orig.departure_seconds >= ?
          AND t.service_id IN ({placeholders})
        ORDER BY st_dest.arrival_seconds ASC, st_orig.departure_seconds ASC, t.trip_id ASC
        """,
        (origin.stop_id, destination.stop_id, departure_seconds, *active_service_ids),
    ).fetchall()

    results: list[tuple[int, str, Itinerary]] = []
    for row in rows:
        arr_sec = int(row["arr_sec"])
        trip_id = str(row["trip_id"])
        dep_time = str(row["dep_time"])
        arr_time = str(row["arr_time"])
        stops_count = int(row["dest_seq"]) - int(row["orig_seq"])
        total_minutes = max(0, (arr_sec - departure_seconds) // 60)

        leg = TransitLeg(
            route_id=str(row["route_id"]),
            route_short_name=str(row["route_short_name"]),
            route_color=str(row["route_color"] or "2563EB"),
            trip_id=trip_id,
            trip_headsign=row["trip_headsign"],
            trip_headsign_en=row["trip_headsign_en"],
            from_stop=origin,
            to_stop=destination,
            departure_time=dep_time,
            arrival_time=arr_time,
            stops_count=stops_count,
        )
        itinerary = Itinerary(
            transfers=0,
            departure_time=dep_time,
            arrival_time=arr_time,
            total_minutes=total_minutes,
            legs=[leg],
        )
        results.append((arr_sec, trip_id, itinerary))

    return results


def plan_trip(
    origin_stop_id: str,
    destination_stop_id: str,
    *,
    departure_time: str | None = None,
    date_str: str | None = None,
    now_dt: datetime | None = None,
    max_results: int = 5,
    db_path: Path | str | None = None,
) -> PlanResponse:
    """Plan ranked direct (0-transfer) transit itineraries between two stops."""
    if origin_stop_id == destination_stop_id:
        raise SameOriginDestinationError("Origin and destination stops must be different.")

    reference_dt = now_dt or datetime.now()
    service_date = parse_service_date(date_str, reference_dt)
    departure_seconds = parse_departure_time(departure_time, reference_dt)

    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

    with db_session(resolved) as conn:
        stop_rows = conn.execute(
            """
            SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
            FROM stops
            WHERE stop_id IN (?, ?)
            """,
            (origin_stop_id, destination_stop_id),
        ).fetchall()
        stops_by_id = {str(row["stop_id"]): _row_to_stop(row) for row in stop_rows}

        if origin_stop_id not in stops_by_id:
            raise StopNotFoundError(f"Origin stop not found: {origin_stop_id}")
        if destination_stop_id not in stops_by_id:
            raise StopNotFoundError(f"Destination stop not found: {destination_stop_id}")

        origin = stops_by_id[origin_stop_id]
        destination = stops_by_id[destination_stop_id]
        active_service_ids = get_active_service_ids(conn, service_date)

        candidates = find_direct_itineraries(
            conn,
            origin,
            destination,
            active_service_ids,
            departure_seconds,
        )

    candidates.sort(
        key=lambda entry: (
            entry[0],
            entry[2].transfers,
            entry[2].total_minutes,
            entry[2].departure_time,
            entry[1],
        )
    )
    itineraries = [entry[2] for entry in candidates[:max_results]]
    return PlanResponse(origin=origin, destination=destination, itineraries=itineraries)
