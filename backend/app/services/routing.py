"""A-to-B transit routing service supporting 0-transfer and 1-transfer itineraries."""

from datetime import date, datetime
import math
from pathlib import Path
import re
import sqlite3

from app.db import db_session, get_active_service_ids, resolve_db_path
from app.models import Itinerary, ItineraryLeg, PlanResponse, StopBase, TransitLeg, WalkLeg
from app.providers.base import StopNotFoundError
from app.services.transit_queries import DatabaseNotInitializedError

_TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")

# OpenSpec Assumption A4: walking transfer radius, speed, and minimum transfer buffer.
MAX_WALK_METERS = 400.0
WALK_SPEED_MPS = 1.2
MIN_TRANSFER_BUFFER_SECONDS = 120
EARTH_RADIUS_METERS = 6_371_000.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    sin_dphi = math.sin(delta_phi / 2.0)
    sin_dlambda = math.sin(delta_lambda / 2.0)
    a = sin_dphi * sin_dphi + math.cos(phi1) * math.cos(phi2) * sin_dlambda * sin_dlambda
    return 2.0 * EARTH_RADIUS_METERS * math.asin(math.sqrt(min(1.0, a)))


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


def find_one_transfer_itineraries(
    conn: sqlite3.Connection,
    origin: StopBase,
    destination: StopBase,
    active_service_ids: list[str],
    departure_seconds: int,
) -> list[tuple[int, str, Itinerary]]:
    """Find 1-transfer itineraries via same-stop or <=400m walking transfers."""
    if not active_service_ids:
        return []

    stop_rows = conn.execute(
        """
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        """
    ).fetchall()
    stops_by_id = {str(row["stop_id"]): _row_to_stop(row) for row in stop_rows}
    placeholders = ", ".join("?" for _ in active_service_ids)

    # Leg 1 expansion: reachable intermediate stops from origin.
    leg1_rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_o.departure_time AS dep_time,
               st_o.departure_seconds AS dep_sec,
               st_o.stop_sequence AS orig_seq,
               st_m.stop_id AS mid_stop_id,
               st_m.arrival_time AS arr_time,
               st_m.arrival_seconds AS arr_sec,
               st_m.stop_sequence AS mid_seq
        FROM stop_times st_o
        JOIN stop_times st_m
          ON st_m.trip_id = st_o.trip_id
         AND st_m.stop_sequence > st_o.stop_sequence
        JOIN trips t ON t.trip_id = st_o.trip_id
        JOIN routes r ON r.route_id = t.route_id
        WHERE st_o.stop_id = ?
          AND st_o.departure_seconds >= ?
          AND st_m.stop_id NOT IN (?, ?)
          AND t.service_id IN ({placeholders})
        ORDER BY st_m.arrival_seconds ASC, st_o.departure_seconds ASC, t.trip_id ASC
        """,
        (origin.stop_id, departure_seconds, origin.stop_id, destination.stop_id, *active_service_ids),
    ).fetchall()

    # Prune Leg 1 to earliest arrival per (intermediate stop, route_id).
    best_leg1: dict[tuple[str, str], sqlite3.Row] = {}
    for row in leg1_rows:
        key = (str(row["mid_stop_id"]), str(row["route_id"]))
        if key not in best_leg1 or int(row["arr_sec"]) < int(best_leg1[key]["arr_sec"]):
            best_leg1[key] = row

    if not best_leg1:
        return []

    # Build transfer states (same-stop + walking <= 400m) keeping earliest board time per (board_stop, route1).
    best_transfers: dict[
        tuple[str, str],
        tuple[int, float, int, str, sqlite3.Row],
    ] = {}

    def _consider_transfer(
        board_stop_id: str,
        route_id_1: str,
        earliest_board_2: int,
        walk_meters: float,
        walk_seconds: int,
        mid_stop_id: str,
        leg1_row: sqlite3.Row,
    ) -> None:
        key = (board_stop_id, route_id_1)
        prev = best_transfers.get(key)
        if prev is None or (earliest_board_2, walk_meters) < (prev[0], prev[1]):
            best_transfers[key] = (
                earliest_board_2,
                walk_meters,
                walk_seconds,
                mid_stop_id,
                leg1_row,
            )

    for (mid_stop_id, route_id_1), leg1_row in best_leg1.items():
        mid_stop = stops_by_id.get(mid_stop_id)
        if mid_stop is None:
            continue
        arr_1 = int(leg1_row["arr_sec"])

        # Same-stop transfer edge (0m walk + 2 min buffer).
        _consider_transfer(
            board_stop_id=mid_stop_id,
            route_id_1=route_id_1,
            earliest_board_2=arr_1 + MIN_TRANSFER_BUFFER_SECONDS,
            walk_meters=0.0,
            walk_seconds=0,
            mid_stop_id=mid_stop_id,
            leg1_row=leg1_row,
        )

        # Nearby walking transfer edges (<= 400m Haversine + 2 min buffer).
        for cand_id, cand_stop in stops_by_id.items():
            if cand_id in (origin.stop_id, destination.stop_id, mid_stop_id):
                continue
            distance = haversine_meters(
                mid_stop.stop_lat,
                mid_stop.stop_lon,
                cand_stop.stop_lat,
                cand_stop.stop_lon,
            )
            if distance <= MAX_WALK_METERS:
                walk_seconds = math.ceil(distance / WALK_SPEED_MPS)
                _consider_transfer(
                    board_stop_id=cand_id,
                    route_id_1=route_id_1,
                    earliest_board_2=arr_1 + walk_seconds + MIN_TRANSFER_BUFFER_SECONDS,
                    walk_meters=distance,
                    walk_seconds=walk_seconds,
                    mid_stop_id=mid_stop_id,
                    leg1_row=leg1_row,
                )

    min_board_by_stop: dict[str, int] = {}
    for (board_stop_id, _route_id_1), transfer_state in best_transfers.items():
        eb = transfer_state[0]
        if board_stop_id not in min_board_by_stop or eb < min_board_by_stop[board_stop_id]:
            min_board_by_stop[board_stop_id] = eb

    if not min_board_by_stop:
        return []

    board_stop_ids = list(min_board_by_stop.keys())
    global_min_board = min(min_board_by_stop.values())
    board_placeholders = ", ".join("?" for _ in board_stop_ids)

    # Leg 2 completion: active trips from any reachable transfer stop to destination.
    leg2_rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_b.stop_id AS board_stop_id,
               st_b.departure_time AS dep_time,
               st_b.departure_seconds AS dep_sec,
               st_b.stop_sequence AS board_seq,
               st_d.arrival_time AS arr_time,
               st_d.arrival_seconds AS arr_sec,
               st_d.stop_sequence AS dest_seq
        FROM stop_times st_b
        JOIN stop_times st_d
          ON st_d.trip_id = st_b.trip_id
         AND st_d.stop_sequence > st_b.stop_sequence
        JOIN trips t ON t.trip_id = st_b.trip_id
        JOIN routes r ON r.route_id = t.route_id
        WHERE st_b.stop_id IN ({board_placeholders})
          AND st_d.stop_id = ?
          AND st_b.departure_seconds >= ?
          AND t.service_id IN ({placeholders})
        ORDER BY st_d.arrival_seconds ASC, st_b.departure_seconds ASC, t.trip_id ASC
        """,
        (*board_stop_ids, destination.stop_id, global_min_board, *active_service_ids),
    ).fetchall()

    transfers_by_stop: dict[str, list[tuple[str, int, float, int, str, sqlite3.Row]]] = {}
    for (board_stop_id, route_id_1), (eb, walk_m, walk_s, mid_id, l1_row) in best_transfers.items():
        transfers_by_stop.setdefault(board_stop_id, []).append(
            (route_id_1, eb, walk_m, walk_s, mid_id, l1_row)
        )

    # Deduplicate by (route_id_1, route_id_2) keeping earliest arrival, then shortest walk.
    best_by_route_pair: dict[tuple[str, str], tuple[int, float, int, str, Itinerary]] = {}
    for l2_row in leg2_rows:
        board_stop_id = str(l2_row["board_stop_id"])
        dep_2 = int(l2_row["dep_sec"])
        arr_2 = int(l2_row["arr_sec"])
        route_id_2 = str(l2_row["route_id"])
        board_stop = stops_by_id.get(board_stop_id)
        if board_stop is None:
            continue

        for route_id_1, eb, walk_m, walk_s, mid_stop_id, l1_row in transfers_by_stop.get(board_stop_id, []):
            if route_id_1 == route_id_2 or dep_2 < eb:
                continue

            pair_key = (route_id_1, route_id_2)
            total_minutes = max(0, (arr_2 - departure_seconds) // 60)
            rank_key = (arr_2, walk_m, total_minutes)
            existing = best_by_route_pair.get(pair_key)
            if existing is not None and rank_key >= (existing[0], existing[1], existing[2]):
                continue

            mid_stop = stops_by_id[mid_stop_id]
            leg1 = TransitLeg(
                route_id=route_id_1,
                route_short_name=str(l1_row["route_short_name"]),
                route_color=str(l1_row["route_color"] or "2563EB"),
                trip_id=str(l1_row["trip_id"]),
                trip_headsign=l1_row["trip_headsign"],
                trip_headsign_en=l1_row["trip_headsign_en"],
                from_stop=origin,
                to_stop=mid_stop,
                departure_time=str(l1_row["dep_time"]),
                arrival_time=str(l1_row["arr_time"]),
                stops_count=int(l1_row["mid_seq"]) - int(l1_row["orig_seq"]),
            )
            leg2 = TransitLeg(
                route_id=route_id_2,
                route_short_name=str(l2_row["route_short_name"]),
                route_color=str(l2_row["route_color"] or "2563EB"),
                trip_id=str(l2_row["trip_id"]),
                trip_headsign=l2_row["trip_headsign"],
                trip_headsign_en=l2_row["trip_headsign_en"],
                from_stop=board_stop,
                to_stop=destination,
                departure_time=str(l2_row["dep_time"]),
                arrival_time=str(l2_row["arr_time"]),
                stops_count=int(l2_row["dest_seq"]) - int(l2_row["board_seq"]),
            )

            legs: list[ItineraryLeg]
            if walk_m > 0.0:
                walk_leg = WalkLeg(
                    from_stop=mid_stop,
                    to_stop=board_stop,
                    distance_meters=round(walk_m),
                    duration_minutes=max(1, math.ceil(walk_s / 60)),
                )
                legs = [leg1, walk_leg, leg2]
            else:
                legs = [leg1, leg2]

            itinerary = Itinerary(
                transfers=1,
                departure_time=str(l1_row["dep_time"]),
                arrival_time=str(l2_row["arr_time"]),
                total_minutes=total_minutes,
                legs=legs,
            )
            tie_key = f"{l1_row['trip_id']}|{l2_row['trip_id']}"
            best_by_route_pair[pair_key] = (arr_2, walk_m, total_minutes, tie_key, itinerary)

    return [(entry[0], entry[3], entry[4]) for entry in best_by_route_pair.values()]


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
    """Plan ranked 0-transfer and 1-transfer transit itineraries between two stops."""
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
        candidates.extend(
            find_one_transfer_itineraries(
                conn,
                origin,
                destination,
                active_service_ids,
                departure_seconds,
            )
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
