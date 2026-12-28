"""A-to-B transit routing service supporting 0/1-transfer itineraries and nearby-stop walks."""

from datetime import date, datetime
import math
from pathlib import Path
import re
import sqlite3

from app.db import db_session, format_seconds_to_gtfs_time, get_active_service_ids
from app.models import Itinerary, ItineraryLeg, PlanResponse, StopBase, TransitLeg, WalkLeg
from app.providers.base import StopNotFoundError
from app.services.geo import EARTH_RADIUS_METERS, haversine_meters
from app.services.mappers import DEFAULT_ROUTE_COLOR, require_db_path, row_to_stop
from app.services.routing_geometry import enrich_itineraries_geometry

_TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")

# OpenSpec Assumption A4: walking transfer radius, speed, and minimum transfer buffer.
MAX_WALK_METERS = 400.0
MAX_NEARBY_WALK_METERS = 900.0
MAX_DIRECT_CANDIDATE_STOPS = 50
MAX_TRANSFER_CANDIDATE_STOPS = 28
MAX_PLACE_ACCESS_WALK_METERS = 2500.0
_MIN_ACCESS_WALK_METERS = 25.0
WALK_SPEED_MPS = 1.2
MIN_TRANSFER_BUFFER_SECONDS = 120
# Fast initial window keeps real Israeli GTFS queries sub-second; falls back to full day if empty.
DEPARTURE_WINDOW_SECONDS = 7200
_WALK_LAT_DEG = 0.0045
_WALK_LON_DEG = 0.0055
_WALK_GRID_LAT = 0.0036
_WALK_GRID_LON = 0.0042
_DIVERSITY_LOW_WALK_METERS = 300.0

__all__ = [
    "EARTH_RADIUS_METERS",
    "haversine_meters",
    "SameOriginDestinationError",
    "InvalidRoutingTimeError",
    "InvalidRoutingEndpointError",
    "parse_departure_time",
    "parse_service_date",
    "find_nearest_stops",
    "find_nearby_candidate_stops",
    "plan_trip",
]


class SameOriginDestinationError(Exception):
    """Raised when origin and destination refer to the same stop or coordinates."""


class InvalidRoutingTimeError(Exception):
    """Raised when departure_time or date query parameters cannot be parsed."""


class InvalidRoutingEndpointError(Exception):
    """Raised when origin or destination parameters are missing or incomplete."""


def _query_stops_within_radius(
    conn: sqlite3.Connection,
    lat: float,
    lon: float,
    *,
    max_meters: float,
    exact_stop: StopBase | None = None,
) -> list[tuple[float, StopBase]]:
    """Query stops inside the radius bbox using idx_stops_lat_lon and sort by Haversine distance."""
    delta_lat = max_meters / 111_000.0
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    delta_lon = max_meters / (111_000.0 * cos_lat)
    rows = conn.execute(
        """
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        WHERE stop_lat BETWEEN ? AND ?
          AND stop_lon BETWEEN ? AND ?
        """,
        (lat - delta_lat, lat + delta_lat, lon - delta_lon, lon + delta_lon),
    ).fetchall()

    scored: list[tuple[float, StopBase]] = []
    for row in rows:
        stop = row_to_stop(row)
        dist = (
            0.0
            if (exact_stop is not None and stop.stop_id == exact_stop.stop_id)
            else haversine_meters(lat, lon, stop.stop_lat, stop.stop_lon)
        )
        if dist <= max_meters:
            scored.append((dist, stop))
    scored.sort(key=lambda entry: (entry[0], entry[1].stop_id))
    return scored


def _select_spatially_diverse_stops(
    scored: list[tuple[float, StopBase]],
    *,
    exact_stop: StopBase | None,
    max_stops: int,
) -> list[tuple[StopBase, float]]:
    """Keep exact stop + closest 10, then spread remaining slots across ~120m grid cells."""
    selected: list[tuple[StopBase, float]] = []
    seen_ids: set[str] = set()

    if exact_stop is not None:
        selected.append((exact_stop, 0.0))
        seen_ids.add(exact_stop.stop_id)

    closest_cap = min(max_stops, 10 + (1 if exact_stop is not None else 0))
    for dist, stop in scored:
        if stop.stop_id in seen_ids:
            continue
        if len(selected) >= closest_cap:
            break
        selected.append((stop, dist))
        seen_ids.add(stop.stop_id)

    if len(selected) < max_stops:
        seen_cells: set[tuple[int, int]] = {
            (int(s.stop_lat / 0.0011), int(s.stop_lon / 0.0013)) for s, _ in selected
        }
        # One representative per spatial cell keeps distant corridors (e.g. HIT) represented.
        for dist, stop in scored:
            if len(selected) >= max_stops:
                break
            if stop.stop_id in seen_ids:
                continue
            cell = (int(stop.stop_lat / 0.0011), int(stop.stop_lon / 0.0013))
            if cell in seen_cells:
                continue
            seen_cells.add(cell)
            selected.append((stop, dist))
            seen_ids.add(stop.stop_id)

    if len(selected) < max_stops:
        for dist, stop in scored:
            if len(selected) >= max_stops:
                break
            if stop.stop_id in seen_ids:
                continue
            selected.append((stop, dist))
            seen_ids.add(stop.stop_id)

    return selected


def find_nearest_stops(
    conn: sqlite3.Connection,
    lat: float,
    lon: float,
    *,
    max_meters: float = MAX_PLACE_ACCESS_WALK_METERS,
    limit: int = 3,
) -> list[tuple[StopBase, float]]:
    """Return up to limit stops nearest to (lat, lon) within max_meters."""
    scored = _query_stops_within_radius(conn, lat, lon, max_meters=max_meters)
    return [(stop, dist) for dist, stop in scored[:limit]]


def find_nearby_candidate_stops(
    conn: sqlite3.Connection,
    lat: float,
    lon: float,
    *,
    exact_stop: StopBase | None = None,
    max_walk_meters: float = MAX_NEARBY_WALK_METERS,
    fallback_max_meters: float = MAX_PLACE_ACCESS_WALK_METERS,
    max_stops: int = MAX_DIRECT_CANDIDATE_STOPS,
) -> list[tuple[StopBase, float]]:
    """Return spatially diverse stops within max_walk_meters for nearby+walk comparisons."""
    scored = _query_stops_within_radius(
        conn, lat, lon, max_meters=max_walk_meters, exact_stop=exact_stop
    )
    if not scored and exact_stop is None:
        return find_nearest_stops(conn, lat, lon, max_meters=fallback_max_meters, limit=3)
    return _select_spatially_diverse_stops(scored, exact_stop=exact_stop, max_stops=max_stops)


def _resolve_endpoint_candidates(
    conn: sqlite3.Connection,
    *,
    stop_id: str | None,
    lat: float | None,
    lon: float | None,
    name: str | None,
    default_label: str,
    placeholder_id: str,
    stops_by_id: dict[str, StopBase],
    not_found_label: str,
) -> tuple[StopBase, list[tuple[StopBase, float]], list[tuple[StopBase, float]]]:
    """Resolve an endpoint and run one spatial query to build both direct and transfer sets."""
    if stop_id:
        if stop_id not in stops_by_id:
            raise StopNotFoundError(f"{not_found_label}: {stop_id}")
        display_stop = stops_by_id[stop_id]
        exact_stop: StopBase | None = display_stop
        query_lat, query_lon = display_stop.stop_lat, display_stop.stop_lon
    else:
        assert lat is not None and lon is not None
        display_stop = StopBase(
            stop_id=placeholder_id,
            stop_code=None,
            stop_name=(name or default_label).strip() or default_label,
            stop_name_en=None,
            stop_lat=lat,
            stop_lon=lon,
        )
        exact_stop = None
        query_lat, query_lon = lat, lon

    scored = _query_stops_within_radius(
        conn, query_lat, query_lon, max_meters=MAX_NEARBY_WALK_METERS, exact_stop=exact_stop
    )
    if not scored and exact_stop is None:
        fallback = find_nearest_stops(conn, query_lat, query_lon, max_meters=MAX_PLACE_ACCESS_WALK_METERS, limit=3)
        return display_stop, fallback, fallback

    direct_cands = _select_spatially_diverse_stops(
        scored, exact_stop=exact_stop, max_stops=MAX_DIRECT_CANDIDATE_STOPS
    )
    transfer_cands = _select_spatially_diverse_stops(
        scored, exact_stop=exact_stop, max_stops=MAX_TRANSFER_CANDIDATE_STOPS
    )
    return display_stop, direct_cands, transfer_cands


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


def _build_walk_leg(from_stop: StopBase, to_stop: StopBase, distance_meters: float) -> WalkLeg:
    walk_seconds = math.ceil(distance_meters / WALK_SPEED_MPS)
    return WalkLeg(
        from_stop=from_stop,
        to_stop=to_stop,
        distance_meters=round(distance_meters),
        duration_minutes=max(1, math.ceil(walk_seconds / 60)),
    )


def _departure_window_clause(
    column: str,
    departure_seconds: int,
    window_end_seconds: int | None,
) -> tuple[str, tuple[int, ...]]:
    if window_end_seconds is not None:
        return f"{column} BETWEEN ? AND ?", (departure_seconds, window_end_seconds)
    return f"{column} >= ?", (departure_seconds,)


def _find_direct_multi_stop(
    conn: sqlite3.Connection,
    *,
    display_origin: StopBase,
    display_dest: StopBase,
    origin_candidates: list[tuple[StopBase, float]],
    dest_candidates: list[tuple[StopBase, float]],
    active_service_ids: list[str],
    departure_seconds: int,
    window_end_seconds: int | None,
) -> list[tuple[int, float, str, Itinerary]]:
    """Batched 0-transfer search comparing exact stops with nearby-stop + walk options."""
    if not active_service_ids or not origin_candidates or not dest_candidates:
        return []

    orig_map = {s.stop_id: (s, dist) for s, dist in origin_candidates}
    dest_map = {s.stop_id: (s, dist) for s, dist in dest_candidates}
    orig_ph = ", ".join("?" for _ in orig_map)
    dest_ph = ", ".join("?" for _ in dest_map)
    svc_ph = ", ".join("?" for _ in active_service_ids)
    dep_clause, dep_params = _departure_window_clause(
        "st_orig.departure_seconds", departure_seconds, window_end_seconds
    )

    rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_orig.stop_id AS orig_stop_id,
               st_orig.departure_time AS dep_time,
               st_orig.departure_seconds AS dep_sec,
               st_orig.stop_sequence AS orig_seq,
               st_dest.stop_id AS dest_stop_id,
               st_dest.arrival_time AS arr_time,
               st_dest.arrival_seconds AS arr_sec,
               st_dest.stop_sequence AS dest_seq
        FROM stop_times st_orig
        JOIN stop_times st_dest
          ON st_dest.trip_id = st_orig.trip_id
         AND st_dest.stop_sequence > st_orig.stop_sequence
        JOIN trips t ON t.trip_id = st_orig.trip_id
        JOIN routes r ON r.route_id = t.route_id
        WHERE st_orig.stop_id IN ({orig_ph})
          AND st_dest.stop_id IN ({dest_ph})
          AND {dep_clause}
          AND t.service_id IN ({svc_ph})
        """,
        (*orig_map.keys(), *dest_map.keys(), *dep_params, *active_service_ids),
    ).fetchall()

    best_by_route: dict[str, tuple[int, float, int, str, Itinerary]] = {}
    for row in rows:
        orig_id = str(row["orig_stop_id"])
        dest_id = str(row["dest_stop_id"])
        if orig_id == dest_id:
            continue

        orig_stop, orig_walk_m = orig_map[orig_id]
        dest_stop, dest_walk_m = dest_map[dest_id]
        has_access_walk = orig_id != display_origin.stop_id and orig_walk_m >= _MIN_ACCESS_WALK_METERS
        has_egress_walk = dest_id != display_dest.stop_id and dest_walk_m >= _MIN_ACCESS_WALK_METERS
        access_walk_sec = math.ceil(orig_walk_m / WALK_SPEED_MPS) if has_access_walk else 0
        egress_walk_sec = math.ceil(dest_walk_m / WALK_SPEED_MPS) if has_egress_walk else 0

        dep_sec = int(row["dep_sec"])
        if dep_sec < departure_seconds + access_walk_sec:
            continue

        final_arr_sec = int(row["arr_sec"]) + egress_walk_sec
        total_walk_m = (orig_walk_m if has_access_walk else 0.0) + (
            dest_walk_m if has_egress_walk else 0.0
        )
        route_id = str(row["route_id"])
        trip_id = str(row["trip_id"])
        rank_key = (final_arr_sec, total_walk_m, dep_sec, trip_id)

        existing = best_by_route.get(route_id)
        if existing is not None and rank_key >= (existing[0], existing[1], existing[2], existing[3]):
            continue

        transit_leg = TransitLeg(
            route_id=route_id,
            route_short_name=str(row["route_short_name"]),
            route_color=str(row["route_color"] or DEFAULT_ROUTE_COLOR),
            trip_id=trip_id,
            trip_headsign=row["trip_headsign"],
            trip_headsign_en=row["trip_headsign_en"],
            from_stop=orig_stop,
            to_stop=dest_stop,
            departure_time=str(row["dep_time"]),
            arrival_time=str(row["arr_time"]),
            stops_count=int(row["dest_seq"]) - int(row["orig_seq"]),
        )
        legs: list[ItineraryLeg] = [transit_leg]
        dep_time = str(row["dep_time"])
        arr_time = str(row["arr_time"])
        if has_access_walk:
            legs.insert(0, _build_walk_leg(display_origin, orig_stop, orig_walk_m))
            dep_time = format_seconds_to_gtfs_time(departure_seconds)
        if has_egress_walk:
            legs.append(_build_walk_leg(dest_stop, display_dest, dest_walk_m))
            arr_time = format_seconds_to_gtfs_time(final_arr_sec)

        itinerary = Itinerary(
            transfers=0,
            departure_time=dep_time,
            arrival_time=arr_time,
            total_minutes=max(0, (final_arr_sec - departure_seconds) // 60),
            legs=legs,
        )
        best_by_route[route_id] = (final_arr_sec, total_walk_m, dep_sec, trip_id, itinerary)

    return [(entry[0], entry[1], entry[3], entry[4]) for entry in best_by_route.values()]


def _load_transfer_stops_grid(
    conn: sqlite3.Connection,
    mid_stop_ids: set[str],
) -> tuple[dict[str, StopBase], dict[tuple[int, int], list[StopBase]]]:
    """Load only stops within walking bbox of reachable mid stops into a ~400m spatial grid."""
    if not mid_stop_ids:
        return {}, {}

    placeholders = ", ".join("?" for _ in mid_stop_ids)
    mid_rows = conn.execute(
        f"""
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        WHERE stop_id IN ({placeholders})
        """,
        tuple(mid_stop_ids),
    ).fetchall()
    if not mid_rows:
        return {}, {}

    min_lat = min(float(r["stop_lat"]) for r in mid_rows) - _WALK_LAT_DEG
    max_lat = max(float(r["stop_lat"]) for r in mid_rows) + _WALK_LAT_DEG
    min_lon = min(float(r["stop_lon"]) for r in mid_rows) - _WALK_LON_DEG
    max_lon = max(float(r["stop_lon"]) for r in mid_rows) + _WALK_LON_DEG

    bbox_rows = conn.execute(
        """
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        WHERE stop_lat BETWEEN ? AND ?
          AND stop_lon BETWEEN ? AND ?
        """,
        (min_lat, max_lat, min_lon, max_lon),
    ).fetchall()

    stops_by_id: dict[str, StopBase] = {}
    grid: dict[tuple[int, int], list[StopBase]] = {}
    for row in bbox_rows:
        stop = row_to_stop(row)
        stops_by_id[stop.stop_id] = stop
        cell = (int(stop.stop_lat / _WALK_GRID_LAT), int(stop.stop_lon / _WALK_GRID_LON))
        grid.setdefault(cell, []).append(stop)
    return stops_by_id, grid


def _find_one_transfer_multi_stop(
    conn: sqlite3.Connection,
    *,
    display_origin: StopBase,
    display_dest: StopBase,
    origin_candidates: list[tuple[StopBase, float]],
    dest_candidates: list[tuple[StopBase, float]],
    active_service_ids: list[str],
    departure_seconds: int,
    window_end_seconds: int | None,
) -> list[tuple[int, float, str, Itinerary]]:
    """Batched 1-transfer search comparing exact stops with nearby-stop + walk options."""
    if not active_service_ids or not origin_candidates or not dest_candidates:
        return []

    orig_map = {s.stop_id: (s, dist) for s, dist in origin_candidates}
    dest_map = {s.stop_id: (s, dist) for s, dist in dest_candidates}
    orig_id_set = set(orig_map.keys())
    dest_id_set = set(dest_map.keys())
    orig_ph = ", ".join("?" for _ in orig_map)
    dest_ph = ", ".join("?" for _ in dest_map)
    svc_ph = ", ".join("?" for _ in active_service_ids)
    dep_clause, dep_params = _departure_window_clause(
        "st_o.departure_seconds", departure_seconds, window_end_seconds
    )

    leg1_rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_o.stop_id AS orig_stop_id,
               st_o.departure_time AS dep_time,
               st_o.departure_seconds AS dep_sec,
               st_o.stop_sequence AS orig_seq,
               st_m.stop_id AS mid_stop_id,
               st_m.arrival_time AS arr_time,
               st_m.arrival_seconds AS arr_sec,
               st_m.stop_sequence AS mid_seq
        FROM stop_times st_o
        JOIN trips t ON t.trip_id = st_o.trip_id
        JOIN routes r ON r.route_id = t.route_id
        JOIN stop_times st_m
          ON st_m.trip_id = st_o.trip_id
         AND st_m.stop_sequence > st_o.stop_sequence
        WHERE st_o.stop_id IN ({orig_ph})
          AND {dep_clause}
          AND t.service_id IN ({svc_ph})
        ORDER BY st_m.arrival_seconds ASC, st_o.departure_seconds ASC, t.trip_id ASC
        """,
        (*orig_map.keys(), *dep_params, *active_service_ids),
    ).fetchall()

    best_leg1: dict[tuple[str, str], tuple[int, float, sqlite3.Row]] = {}
    for row in leg1_rows:
        orig_id = str(row["orig_stop_id"])
        mid_stop_id = str(row["mid_stop_id"])
        if mid_stop_id in orig_id_set or mid_stop_id == display_dest.stop_id or mid_stop_id in dest_id_set:
            continue

        _, orig_walk_m = orig_map[orig_id]
        has_access_walk = orig_id != display_origin.stop_id and orig_walk_m >= _MIN_ACCESS_WALK_METERS
        access_walk_sec = math.ceil(orig_walk_m / WALK_SPEED_MPS) if has_access_walk else 0
        if int(row["dep_sec"]) < departure_seconds + access_walk_sec:
            continue

        arr_1 = int(row["arr_sec"])
        eff_walk_m = orig_walk_m if has_access_walk else 0.0
        key = (mid_stop_id, str(row["route_id"]))
        prev = best_leg1.get(key)
        if prev is None or (arr_1, eff_walk_m) < (prev[0], prev[1]):
            best_leg1[key] = (arr_1, eff_walk_m, row)

    if not best_leg1:
        return []

    mid_stop_ids = {mid_id for mid_id, _ in best_leg1}
    stops_by_id, walk_grid = _load_transfer_stops_grid(conn, mid_stop_ids)
    if not stops_by_id:
        return []

    best_transfers: dict[tuple[str, str], tuple[int, float, float, float, str, sqlite3.Row]] = {}
    nearby_cache: dict[str, list[tuple[str, float]]] = {}

    def _get_nearby_walk_stops(mid_stop: StopBase) -> list[tuple[str, float]]:
        cached = nearby_cache.get(mid_stop.stop_id)
        if cached is not None:
            return cached
        found: list[tuple[str, float]] = []
        cell_lat = int(mid_stop.stop_lat / _WALK_GRID_LAT)
        cell_lon = int(mid_stop.stop_lon / _WALK_GRID_LON)
        for d_lat in (-1, 0, 1):
            for d_lon in (-1, 0, 1):
                for cand_stop in walk_grid.get((cell_lat + d_lat, cell_lon + d_lon), ()):
                    cand_id = cand_stop.stop_id
                    if cand_id in orig_id_set or cand_id in dest_id_set or cand_id == mid_stop.stop_id:
                        continue
                    distance = haversine_meters(
                        mid_stop.stop_lat, mid_stop.stop_lon, cand_stop.stop_lat, cand_stop.stop_lon
                    )
                    if distance <= MAX_WALK_METERS:
                        found.append((cand_id, distance))
        nearby_cache[mid_stop.stop_id] = found
        return found

    def _consider_transfer(
        board_stop_id: str,
        route_id_1: str,
        earliest_board_2: int,
        transfer_walk_m: float,
        access_walk_m: float,
        mid_stop_id: str,
        leg1_row: sqlite3.Row,
    ) -> None:
        key = (board_stop_id, route_id_1)
        prev = best_transfers.get(key)
        total_w = access_walk_m + transfer_walk_m
        if prev is None or (earliest_board_2, total_w) < (prev[0], prev[1]):
            best_transfers[key] = (
                earliest_board_2,
                total_w,
                transfer_walk_m,
                access_walk_m,
                mid_stop_id,
                leg1_row,
            )

    for (mid_stop_id, route_id_1), (arr_1, access_walk_m, leg1_row) in best_leg1.items():
        mid_stop = stops_by_id.get(mid_stop_id)
        if mid_stop is None:
            continue
        _consider_transfer(
            mid_stop_id, route_id_1, arr_1 + MIN_TRANSFER_BUFFER_SECONDS, 0.0, access_walk_m, mid_stop_id, leg1_row
        )
        for cand_id, distance in _get_nearby_walk_stops(mid_stop):
            walk_seconds = math.ceil(distance / WALK_SPEED_MPS)
            _consider_transfer(
                cand_id,
                route_id_1,
                arr_1 + walk_seconds + MIN_TRANSFER_BUFFER_SECONDS,
                distance,
                access_walk_m,
                mid_stop_id,
                leg1_row,
            )

    if not best_transfers:
        return []

    transfers_by_stop: dict[str, list[tuple[str, int, float, float, str, sqlite3.Row]]] = {}
    global_min_board = min(entry[0] for entry in best_transfers.values())
    for (board_stop_id, route_id_1), (eb, _, tx_walk_m, access_walk_m, mid_id, l1_row) in best_transfers.items():
        transfers_by_stop.setdefault(board_stop_id, []).append(
            (route_id_1, eb, tx_walk_m, access_walk_m, mid_id, l1_row)
        )

    upper_bound = window_end_seconds + 5400 if window_end_seconds is not None else None
    if upper_bound is not None and global_min_board > upper_bound:
        return []
    dest_clause, dest_params = _departure_window_clause(
        "st_d.departure_seconds", global_min_board, upper_bound
    )

    leg2_rows = conn.execute(
        f"""
        SELECT t.trip_id, t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color,
               st_b.stop_id AS board_stop_id,
               st_b.departure_time AS dep_time,
               st_b.departure_seconds AS dep_sec,
               st_b.stop_sequence AS board_seq,
               st_d.stop_id AS dest_stop_id,
               st_d.arrival_time AS arr_time,
               st_d.arrival_seconds AS arr_sec,
               st_d.stop_sequence AS dest_seq
        FROM stop_times st_d
        JOIN trips t ON t.trip_id = st_d.trip_id
        JOIN routes r ON r.route_id = t.route_id
        JOIN stop_times st_b
          ON st_b.trip_id = st_d.trip_id
         AND st_b.stop_sequence < st_d.stop_sequence
        WHERE st_d.stop_id IN ({dest_ph})
          AND {dest_clause}
          AND st_b.departure_seconds >= ?
          AND t.service_id IN ({svc_ph})
        ORDER BY st_d.arrival_seconds ASC, st_b.departure_seconds ASC, t.trip_id ASC
        """,
        (*dest_map.keys(), *dest_params, global_min_board, *active_service_ids),
    ).fetchall()

    best_by_route_pair: dict[tuple[str, str], tuple[int, float, int, str, Itinerary]] = {}
    for l2_row in leg2_rows:
        board_stop_id = str(l2_row["board_stop_id"])
        stop_transfers = transfers_by_stop.get(board_stop_id)
        if not stop_transfers:
            continue

        dest_id = str(l2_row["dest_stop_id"])
        if board_stop_id == dest_id:
            continue

        dest_stop, dest_walk_m = dest_map[dest_id]
        has_egress_walk = dest_id != display_dest.stop_id and dest_walk_m >= _MIN_ACCESS_WALK_METERS
        egress_walk_sec = math.ceil(dest_walk_m / WALK_SPEED_MPS) if has_egress_walk else 0
        egress_walk_m = dest_walk_m if has_egress_walk else 0.0

        dep_2 = int(l2_row["dep_sec"])
        final_arr_sec = int(l2_row["arr_sec"]) + egress_walk_sec
        route_id_2 = str(l2_row["route_id"])
        board_stop = stops_by_id.get(board_stop_id)
        if board_stop is None:
            continue

        for route_id_1, eb, tx_walk_m, access_walk_m, mid_stop_id, l1_row in stop_transfers:
            if route_id_1 == route_id_2 or dep_2 < eb:
                continue

            total_walk_m = access_walk_m + tx_walk_m + egress_walk_m
            total_minutes = max(0, (final_arr_sec - departure_seconds) // 60)
            pair_key = (route_id_1, route_id_2)
            rank_key = (final_arr_sec, total_walk_m, total_minutes)
            existing = best_by_route_pair.get(pair_key)
            if existing is not None and rank_key >= (existing[0], existing[1], existing[2]):
                continue

            orig_stop_id = str(l1_row["orig_stop_id"])
            orig_stop, orig_walk_m = orig_map[orig_stop_id]
            has_access_walk = orig_stop_id != display_origin.stop_id and orig_walk_m >= _MIN_ACCESS_WALK_METERS
            mid_stop = stops_by_id[mid_stop_id]

            leg1 = TransitLeg(
                route_id=route_id_1,
                route_short_name=str(l1_row["route_short_name"]),
                route_color=str(l1_row["route_color"] or DEFAULT_ROUTE_COLOR),
                trip_id=str(l1_row["trip_id"]),
                trip_headsign=l1_row["trip_headsign"],
                trip_headsign_en=l1_row["trip_headsign_en"],
                from_stop=orig_stop,
                to_stop=mid_stop,
                departure_time=str(l1_row["dep_time"]),
                arrival_time=str(l1_row["arr_time"]),
                stops_count=int(l1_row["mid_seq"]) - int(l1_row["orig_seq"]),
            )
            leg2 = TransitLeg(
                route_id=route_id_2,
                route_short_name=str(l2_row["route_short_name"]),
                route_color=str(l2_row["route_color"] or DEFAULT_ROUTE_COLOR),
                trip_id=str(l2_row["trip_id"]),
                trip_headsign=l2_row["trip_headsign"],
                trip_headsign_en=l2_row["trip_headsign_en"],
                from_stop=board_stop,
                to_stop=dest_stop,
                departure_time=str(l2_row["dep_time"]),
                arrival_time=str(l2_row["arr_time"]),
                stops_count=int(l2_row["dest_seq"]) - int(l2_row["board_seq"]),
            )

            legs: list[ItineraryLeg] = []
            dep_time = str(l1_row["dep_time"])
            arr_time = str(l2_row["arr_time"])
            if has_access_walk:
                legs.append(_build_walk_leg(display_origin, orig_stop, orig_walk_m))
                dep_time = format_seconds_to_gtfs_time(departure_seconds)
            legs.append(leg1)
            if tx_walk_m > 0.0:
                legs.append(_build_walk_leg(mid_stop, board_stop, tx_walk_m))
            legs.append(leg2)
            if has_egress_walk:
                legs.append(_build_walk_leg(dest_stop, display_dest, dest_walk_m))
                arr_time = format_seconds_to_gtfs_time(final_arr_sec)

            itinerary = Itinerary(
                transfers=1,
                departure_time=dep_time,
                arrival_time=arr_time,
                total_minutes=total_minutes,
                legs=legs,
            )
            tie_key = f"{l1_row['trip_id']}|{l2_row['trip_id']}"
            best_by_route_pair[pair_key] = (final_arr_sec, total_walk_m, total_minutes, tie_key, itinerary)

    return [(entry[0], entry[1], entry[3], entry[4]) for entry in best_by_route_pair.values()]


def _search_multi_stop(
    conn: sqlite3.Connection,
    *,
    display_origin: StopBase,
    display_dest: StopBase,
    origin_candidates: list[tuple[StopBase, float]],
    dest_candidates: list[tuple[StopBase, float]],
    origin_transfer_candidates: list[tuple[StopBase, float]],
    dest_transfer_candidates: list[tuple[StopBase, float]],
    active_service_ids: list[str],
    departure_seconds: int,
    window_end_seconds: int | None,
) -> list[tuple[int, float, str, Itinerary]]:
    direct = _find_direct_multi_stop(
        conn,
        display_origin=display_origin,
        display_dest=display_dest,
        origin_candidates=origin_candidates,
        dest_candidates=dest_candidates,
        active_service_ids=active_service_ids,
        departure_seconds=departure_seconds,
        window_end_seconds=window_end_seconds,
    )
    transfers = _find_one_transfer_multi_stop(
        conn,
        display_origin=display_origin,
        display_dest=display_dest,
        origin_candidates=origin_transfer_candidates,
        dest_candidates=dest_transfer_candidates,
        active_service_ids=active_service_ids,
        departure_seconds=departure_seconds,
        window_end_seconds=window_end_seconds,
    )

    seen_signatures: dict[tuple[object, ...], tuple[int, float, str, Itinerary]] = {}
    for final_arr_sec, total_walk_m, tie_key, itinerary in [*direct, *transfers]:
        route_sig = tuple(leg.route_id for leg in itinerary.legs if isinstance(leg, TransitLeg))
        sig = (route_sig, itinerary.departure_time, itinerary.arrival_time)
        existing = seen_signatures.get(sig)
        if existing is None or (final_arr_sec, total_walk_m, itinerary.total_minutes) < (
            existing[0],
            existing[1],
            existing[3].total_minutes,
        ):
            seen_signatures[sig] = (final_arr_sec, total_walk_m, tie_key, itinerary)

    return list(seen_signatures.values())


def _select_diverse_itineraries(
    candidates: list[tuple[int, float, str, Itinerary]],
    max_results: int,
) -> list[Itinerary]:
    """Keep top max_results, guaranteeing a low-walk or direct comparison slot when available."""
    if len(candidates) <= max_results:
        return [entry[3] for entry in candidates]

    top = list(candidates[:max_results])
    rest = candidates[max_results:]

    has_low_walk = any(entry[1] <= _DIVERSITY_LOW_WALK_METERS for entry in top)
    has_direct = any(entry[3].transfers == 0 for entry in top)

    if not has_low_walk:
        low_walk_alt = next((entry for entry in rest if entry[1] <= _DIVERSITY_LOW_WALK_METERS), None)
        if low_walk_alt is not None:
            top[-1] = low_walk_alt
    elif not has_direct:
        direct_alt = next((entry for entry in rest if entry[3].transfers == 0), None)
        if direct_alt is not None:
            top[-1] = direct_alt

    return [entry[3] for entry in top]


def plan_trip(
    origin_stop_id: str | None = None,
    destination_stop_id: str | None = None,
    *,
    origin_lat: float | None = None,
    origin_lon: float | None = None,
    origin_name: str | None = None,
    destination_lat: float | None = None,
    destination_lon: float | None = None,
    destination_name: str | None = None,
    departure_time: str | None = None,
    date_str: str | None = None,
    now_dt: datetime | None = None,
    max_results: int = 5,
    db_path: Path | str | None = None,
) -> PlanResponse:
    """Plan ranked 0/1-transfer itineraries between stops or geocoded places."""
    has_origin_coords = origin_lat is not None and origin_lon is not None
    has_dest_coords = destination_lat is not None and destination_lon is not None

    if not origin_stop_id and not has_origin_coords:
        raise InvalidRoutingEndpointError("Origin stop ID or coordinates are required.")
    if not destination_stop_id and not has_dest_coords:
        raise InvalidRoutingEndpointError("Destination stop ID or coordinates are required.")
    if (origin_lat is None) != (origin_lon is None):
        raise InvalidRoutingEndpointError("Both origin_lat and origin_lon are required together.")
    if (destination_lat is None) != (destination_lon is None):
        raise InvalidRoutingEndpointError("Both destination_lat and destination_lon are required together.")

    if origin_stop_id and destination_stop_id and origin_stop_id == destination_stop_id:
        raise SameOriginDestinationError("Origin and destination stops must be different.")
    if (
        not origin_stop_id
        and not destination_stop_id
        and has_origin_coords
        and has_dest_coords
        and abs(origin_lat - destination_lat) < 1e-6  # type: ignore[operator]
        and abs(origin_lon - destination_lon) < 1e-6  # type: ignore[operator]
    ):
        raise SameOriginDestinationError("Origin and destination must be different.")

    reference_dt = now_dt or datetime.now()
    service_date = parse_service_date(date_str, reference_dt)
    departure_seconds = parse_departure_time(departure_time, reference_dt)
    resolved = require_db_path(db_path)

    with db_session(resolved) as conn:
        stop_ids_to_load = [sid for sid in (origin_stop_id, destination_stop_id) if sid]
        stops_by_id: dict[str, StopBase] = {}
        if stop_ids_to_load:
            placeholders = ", ".join("?" for _ in stop_ids_to_load)
            stop_rows = conn.execute(
                f"""
                SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
                FROM stops
                WHERE stop_id IN ({placeholders})
                """,
                tuple(stop_ids_to_load),
            ).fetchall()
            stops_by_id = {str(row["stop_id"]): row_to_stop(row) for row in stop_rows}

        display_origin, origin_candidates, origin_transfer_candidates = _resolve_endpoint_candidates(
            conn,
            stop_id=origin_stop_id,
            lat=origin_lat,
            lon=origin_lon,
            name=origin_name,
            default_label="Origin",
            placeholder_id="PLACE_ORIGIN",
            stops_by_id=stops_by_id,
            not_found_label="Origin stop not found",
        )
        display_dest, dest_candidates, dest_transfer_candidates = _resolve_endpoint_candidates(
            conn,
            stop_id=destination_stop_id,
            lat=destination_lat,
            lon=destination_lon,
            name=destination_name,
            default_label="Destination",
            placeholder_id="PLACE_DEST",
            stops_by_id=stops_by_id,
            not_found_label="Destination stop not found",
        )

        active_service_ids = get_active_service_ids(conn, service_date)
        candidates = _search_multi_stop(
            conn,
            display_origin=display_origin,
            display_dest=display_dest,
            origin_candidates=origin_candidates,
            dest_candidates=dest_candidates,
            origin_transfer_candidates=origin_transfer_candidates,
            dest_transfer_candidates=dest_transfer_candidates,
            active_service_ids=active_service_ids,
            departure_seconds=departure_seconds,
            window_end_seconds=departure_seconds + DEPARTURE_WINDOW_SECONDS,
        )
        # Retry unbounded if sparse schedule (e.g. Saturday or late night) returned nothing inside 2h.
        if not candidates and active_service_ids:
            candidates = _search_multi_stop(
                conn,
                display_origin=display_origin,
                display_dest=display_dest,
                origin_candidates=origin_candidates,
                dest_candidates=dest_candidates,
                origin_transfer_candidates=origin_transfer_candidates,
                dest_transfer_candidates=dest_transfer_candidates,
                active_service_ids=active_service_ids,
                departure_seconds=departure_seconds,
                window_end_seconds=None,
            )

        candidates.sort(
            key=lambda entry: (
                entry[0],
                entry[3].transfers,
                entry[1],
                entry[3].total_minutes,
                entry[3].departure_time,
                entry[2],
            )
        )
        itineraries = _select_diverse_itineraries(candidates, max_results)
        itineraries = enrich_itineraries_geometry(conn, itineraries)
    return PlanResponse(origin=display_origin, destination=display_dest, itineraries=itineraries)
