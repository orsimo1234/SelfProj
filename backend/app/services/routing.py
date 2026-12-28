"""A-to-B transit routing service supporting 0-transfer and 1-transfer itineraries."""

from datetime import date, datetime
import math
from pathlib import Path
import re
import sqlite3

from app.db import db_session, format_seconds_to_gtfs_time, get_active_service_ids, resolve_db_path
from app.models import Itinerary, ItineraryLeg, LegStop, PlanResponse, StopBase, TransitLeg, WalkLeg
from app.providers.base import StopNotFoundError
from app.services.transit_queries import DatabaseNotInitializedError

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
EARTH_RADIUS_METERS = 6_371_000.0
# Fast initial window keeps real Israeli GTFS queries sub-second; falls back to full day if empty.
DEPARTURE_WINDOW_SECONDS = 7200
_WALK_LAT_DEG = 0.0045
_WALK_LON_DEG = 0.0055
_DIVERSITY_LOW_WALK_METERS = 300.0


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


class InvalidRoutingEndpointError(Exception):
    """Raised when origin or destination parameters are missing or incomplete."""


def _row_to_stop(row: sqlite3.Row) -> StopBase:
    return StopBase(
        stop_id=str(row["stop_id"]),
        stop_code=row["stop_code"],
        stop_name=str(row["stop_name"]),
        stop_name_en=row["stop_name_en"],
        stop_lat=float(row["stop_lat"]),
        stop_lon=float(row["stop_lon"]),
    )


def find_nearest_stops(
    conn: sqlite3.Connection,
    lat: float,
    lon: float,
    *,
    max_meters: float = MAX_PLACE_ACCESS_WALK_METERS,
    limit: int = 3,
) -> list[tuple[StopBase, float]]:
    """Return up to limit stops nearest to (lat, lon) within max_meters using spatial index."""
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
        stop = _row_to_stop(row)
        dist = haversine_meters(lat, lon, stop.stop_lat, stop.stop_lon)
        if dist <= max_meters:
            scored.append((dist, stop))
    scored.sort(key=lambda entry: (entry[0], entry[1].stop_id))
    return [(stop, dist) for dist, stop in scored[:limit]]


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

    for dist, stop in scored:
        if stop.stop_id in seen_ids:
            continue
        if len(selected) >= min(max_stops, 10 + (1 if exact_stop is not None else 0)):
            break
        selected.append((stop, dist))
        seen_ids.add(stop.stop_id)

    if len(selected) < max_stops:
        seen_cells: set[tuple[int, int]] = {
            (int(s.stop_lat / 0.0011), int(s.stop_lon / 0.0013)) for s, _ in selected
        }
        # Pass 1: one representative per new spatial cell so distant corridors (e.g. HIT) stay included.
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
    delta_lat = max_walk_meters / 111_000.0
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    delta_lon = max_walk_meters / (111_000.0 * cos_lat)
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
        stop = _row_to_stop(row)
        dist = 0.0 if (exact_stop and stop.stop_id == exact_stop.stop_id) else haversine_meters(
            lat, lon, stop.stop_lat, stop.stop_lon
        )
        if dist <= max_walk_meters:
            scored.append((dist, stop))
    scored.sort(key=lambda entry: (entry[0], entry[1].stop_id))

    if not scored and exact_stop is None:
        return find_nearest_stops(conn, lat, lon, max_meters=fallback_max_meters, limit=3)

    return _select_spatially_diverse_stops(scored, exact_stop=exact_stop, max_stops=max_stops)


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
    *,
    window_end_seconds: int | None = None,
) -> list[tuple[int, str, Itinerary]]:
    """Find all 0-transfer direct trips from origin to destination on active services."""
    if not active_service_ids:
        return []

    placeholders = ", ".join("?" for _ in active_service_ids)
    dep_clause = (
        "st_orig.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_orig.departure_seconds >= ?"
    )
    dep_params: tuple[int, ...] = (
        (departure_seconds, window_end_seconds)
        if window_end_seconds is not None
        else (departure_seconds,)
    )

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
          AND {dep_clause}
          AND t.service_id IN ({placeholders})
        ORDER BY st_dest.arrival_seconds ASC, st_orig.departure_seconds ASC, t.trip_id ASC
        LIMIT 25
        """,
        (origin.stop_id, destination.stop_id, *dep_params, *active_service_ids),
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
    *,
    window_end_seconds: int | None = None,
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
    all_stops_list = list(stops_by_id.values())
    placeholders = ", ".join("?" for _ in active_service_ids)

    dep_clause = (
        "st_o.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_o.departure_seconds >= ?"
    )
    dep_params: tuple[int, ...] = (
        (departure_seconds, window_end_seconds)
        if window_end_seconds is not None
        else (departure_seconds,)
    )

    # Leg 1 expansion: reachable intermediate stops from origin within window.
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
        JOIN trips t ON t.trip_id = st_o.trip_id
        JOIN routes r ON r.route_id = t.route_id
        JOIN stop_times st_m
          ON st_m.trip_id = st_o.trip_id
         AND st_m.stop_sequence > st_o.stop_sequence
        WHERE st_o.stop_id = ?
          AND {dep_clause}
          AND st_m.stop_id NOT IN (?, ?)
          AND t.service_id IN ({placeholders})
        ORDER BY st_m.arrival_seconds ASC, st_o.departure_seconds ASC, t.trip_id ASC
        """,
        (origin.stop_id, *dep_params, origin.stop_id, destination.stop_id, *active_service_ids),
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
    best_transfers: dict[tuple[str, str], tuple[int, float, int, str, sqlite3.Row]] = {}
    nearby_cache: dict[str, list[tuple[str, float]]] = {}

    def _get_nearby_walk_stops(mid_stop: StopBase) -> list[tuple[str, float]]:
        cached = nearby_cache.get(mid_stop.stop_id)
        if cached is not None:
            return cached
        found: list[tuple[str, float]] = []
        m_lat, m_lon = mid_stop.stop_lat, mid_stop.stop_lon
        for cand_stop in all_stops_list:
            cand_id = cand_stop.stop_id
            if cand_id in (origin.stop_id, destination.stop_id, mid_stop.stop_id):
                continue
            if abs(m_lat - cand_stop.stop_lat) > _WALK_LAT_DEG or abs(m_lon - cand_stop.stop_lon) > _WALK_LON_DEG:
                continue
            distance = haversine_meters(m_lat, m_lon, cand_stop.stop_lat, cand_stop.stop_lon)
            if distance <= MAX_WALK_METERS:
                found.append((cand_id, distance))
        nearby_cache[mid_stop.stop_id] = found
        return found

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
            best_transfers[key] = (earliest_board_2, walk_meters, walk_seconds, mid_stop_id, leg1_row)

    for (mid_stop_id, route_id_1), leg1_row in best_leg1.items():
        mid_stop = stops_by_id.get(mid_stop_id)
        if mid_stop is None:
            continue
        arr_1 = int(leg1_row["arr_sec"])

        _consider_transfer(
            board_stop_id=mid_stop_id,
            route_id_1=route_id_1,
            earliest_board_2=arr_1 + MIN_TRANSFER_BUFFER_SECONDS,
            walk_meters=0.0,
            walk_seconds=0,
            mid_stop_id=mid_stop_id,
            leg1_row=leg1_row,
        )

        for cand_id, distance in _get_nearby_walk_stops(mid_stop):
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

    if not best_transfers:
        return []

    transfers_by_stop: dict[str, list[tuple[str, int, float, int, str, sqlite3.Row]]] = {}
    global_min_board: int | None = None
    for (board_stop_id, route_id_1), (eb, walk_m, walk_s, mid_id, l1_row) in best_transfers.items():
        transfers_by_stop.setdefault(board_stop_id, []).append(
            (route_id_1, eb, walk_m, walk_s, mid_id, l1_row)
        )
        if global_min_board is None or eb < global_min_board:
            global_min_board = eb

    assert global_min_board is not None
    # Anchor Leg 2 on destination's indexed stop_times rows (fast even on full Israeli GTFS).
    dest_clause = (
        "st_d.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_d.departure_seconds >= ?"
    )
    dest_params: tuple[int, ...] = (
        (global_min_board, window_end_seconds + 5400)
        if window_end_seconds is not None
        else (global_min_board,)
    )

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
        FROM stop_times st_d
        JOIN trips t ON t.trip_id = st_d.trip_id
        JOIN routes r ON r.route_id = t.route_id
        JOIN stop_times st_b
          ON st_b.trip_id = st_d.trip_id
         AND st_b.stop_sequence < st_d.stop_sequence
        WHERE st_d.stop_id = ?
          AND {dest_clause}
          AND st_b.departure_seconds >= ?
          AND t.service_id IN ({placeholders})
        ORDER BY st_d.arrival_seconds ASC, st_b.departure_seconds ASC, t.trip_id ASC
        """,
        (destination.stop_id, *dest_params, global_min_board, *active_service_ids),
    ).fetchall()

    best_by_route_pair: dict[tuple[str, str], tuple[int, float, int, str, Itinerary]] = {}
    for l2_row in leg2_rows:
        board_stop_id = str(l2_row["board_stop_id"])
        stop_transfers = transfers_by_stop.get(board_stop_id)
        if not stop_transfers:
            continue

        dep_2 = int(l2_row["dep_sec"])
        arr_2 = int(l2_row["arr_sec"])
        route_id_2 = str(l2_row["route_id"])
        board_stop = stops_by_id.get(board_stop_id)
        if board_stop is None:
            continue

        for route_id_1, eb, walk_m, walk_s, mid_stop_id, l1_row in stop_transfers:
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


def _build_walk_leg(from_stop: StopBase, to_stop: StopBase, distance_meters: float) -> WalkLeg:
    walk_seconds = math.ceil(distance_meters / WALK_SPEED_MPS)
    return WalkLeg(
        from_stop=from_stop,
        to_stop=to_stop,
        distance_meters=round(distance_meters),
        duration_minutes=max(1, math.ceil(walk_seconds / 60)),
    )


def _search_pairs(
    conn: sqlite3.Connection,
    *,
    origin_stop_id: str | None,
    destination_stop_id: str | None,
    display_origin: StopBase,
    display_dest: StopBase,
    origin_candidates: list[tuple[StopBase, float]],
    dest_candidates: list[tuple[StopBase, float]],
    active_service_ids: list[str],
    departure_seconds: int,
    window_end_seconds: int | None,
) -> list[tuple[int, str, Itinerary]]:
    seen_signatures: dict[tuple[object, ...], tuple[int, str, Itinerary]] = {}

    for orig_stop, orig_walk_m in origin_candidates:
        has_access_walk = not origin_stop_id and orig_walk_m >= _MIN_ACCESS_WALK_METERS
        access_walk_sec = math.ceil(orig_walk_m / WALK_SPEED_MPS) if has_access_walk else 0
        board_after_sec = departure_seconds + access_walk_sec

        for dest_stop, dest_walk_m in dest_candidates:
            if orig_stop.stop_id == dest_stop.stop_id:
                continue

            has_egress_walk = not destination_stop_id and dest_walk_m >= _MIN_ACCESS_WALK_METERS
            egress_walk_sec = math.ceil(dest_walk_m / WALK_SPEED_MPS) if has_egress_walk else 0

            pair_results = find_direct_itineraries(
                conn,
                orig_stop,
                dest_stop,
                active_service_ids,
                board_after_sec,
                window_end_seconds=window_end_seconds,
            )
            if not pair_results or len(pair_results) < 3:
                pair_results.extend(
                    find_one_transfer_itineraries(
                        conn,
                        orig_stop,
                        dest_stop,
                        active_service_ids,
                        board_after_sec,
                        window_end_seconds=window_end_seconds,
                    )
                )

            for transit_arr_sec, tie_key, itinerary in pair_results:
                legs: list[ItineraryLeg] = list(itinerary.legs)
                dep_time = itinerary.departure_time
                final_arr_sec = transit_arr_sec
                arr_time = itinerary.arrival_time

                if has_access_walk:
                    legs.insert(0, _build_walk_leg(display_origin, orig_stop, orig_walk_m))
                    dep_time = format_seconds_to_gtfs_time(departure_seconds)
                if has_egress_walk:
                    legs.append(_build_walk_leg(dest_stop, display_dest, dest_walk_m))
                    final_arr_sec = transit_arr_sec + egress_walk_sec
                    arr_time = format_seconds_to_gtfs_time(final_arr_sec)

                total_minutes = max(0, (final_arr_sec - departure_seconds) // 60)
                wrapped = Itinerary(
                    transfers=itinerary.transfers,
                    departure_time=dep_time,
                    arrival_time=arr_time,
                    total_minutes=total_minutes,
                    legs=legs,
                )
                route_sig = tuple(
                    leg.route_id for leg in itinerary.legs if isinstance(leg, TransitLeg)
                )
                sig = (route_sig, itinerary.departure_time, itinerary.arrival_time)
                existing = seen_signatures.get(sig)
                if existing is None or (final_arr_sec, total_minutes) < (
                    existing[0],
                    existing[2].total_minutes,
                ):
                    seen_signatures[sig] = (final_arr_sec, tie_key, wrapped)

    return list(seen_signatures.values())


def _load_leg_stops(conn: sqlite3.Connection, leg: TransitLeg) -> list[LegStop]:
    """Load ordered stops with scheduled times for a transit leg from stop_times."""
    rows = conn.execute(
        """
        SELECT s.stop_id, s.stop_code, s.stop_name, s.stop_name_en,
               s.stop_lat, s.stop_lon,
               st.arrival_time, st.departure_time, st.stop_sequence
        FROM stop_times st
        JOIN stops s ON s.stop_id = st.stop_id
        WHERE st.trip_id = ?
        ORDER BY st.stop_sequence ASC
        """,
        (leg.trip_id,),
    ).fetchall()
    if not rows:
        return []

    start_idx: int | None = None
    for idx, row in enumerate(rows):
        if str(row["stop_id"]) == leg.from_stop.stop_id and str(row["departure_time"]) == leg.departure_time:
            start_idx = idx
            break
    if start_idx is None:
        for idx, row in enumerate(rows):
            if str(row["stop_id"]) == leg.from_stop.stop_id:
                start_idx = idx
                break
    if start_idx is None:
        return []

    end_idx: int | None = None
    for idx in range(start_idx + 1, len(rows)):
        row = rows[idx]
        if str(row["stop_id"]) == leg.to_stop.stop_id and str(row["arrival_time"]) == leg.arrival_time:
            end_idx = idx
            break
    if end_idx is None:
        for idx in range(start_idx + 1, len(rows)):
            if str(rows[idx]["stop_id"]) == leg.to_stop.stop_id:
                end_idx = idx
                break
    if end_idx is None:
        return []

    return [
        LegStop(
            stop_id=str(row["stop_id"]),
            stop_code=row["stop_code"],
            stop_name=str(row["stop_name"]),
            stop_name_en=row["stop_name_en"],
            stop_lat=float(row["stop_lat"]),
            stop_lon=float(row["stop_lon"]),
            arrival_time=str(row["arrival_time"]),
            departure_time=str(row["departure_time"]),
            stop_sequence=int(row["stop_sequence"]),
        )
        for row in rows[start_idx : end_idx + 1]
    ]


def _clip_shape_to_stops(
    shape_pts: list[tuple[float, float]],
    leg_stops: list[LegStop],
) -> list[list[float]]:
    """Clip a GTFS shape polyline between boarding and alighting stops monotonically."""
    if len(leg_stops) < 2:
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]
    if len(shape_pts) < 2:
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    from_stop = leg_stops[0]
    to_stop = leg_stops[-1]
    n = len(shape_pts)
    cos_lat = max(0.2, math.cos(math.radians(from_stop.stop_lat)))
    scale_lat = 111_000.0
    scale_lon = 111_000.0 * cos_lat

    start_dists = [
        math.hypot((pt[0] - from_stop.stop_lat) * scale_lat, (pt[1] - from_stop.stop_lon) * scale_lon)
        for pt in shape_pts
    ]

    candidate_starts: list[tuple[float, int]] = []
    for idx, dist in enumerate(start_dists):
        if dist <= 150.0:
            left_ok = idx == 0 or dist <= start_dists[idx - 1]
            right_ok = idx == n - 1 or dist <= start_dists[idx + 1]
            if left_ok and right_ok:
                candidate_starts.append((dist, idx))

    if candidate_starts:
        candidate_starts.sort(key=lambda item: (item[0], item[1]))
        start_indices = [idx for _, idx in candidate_starts[:4]]
    else:
        start_indices = [min(range(n), key=lambda idx: start_dists[idx])]

    best_score: tuple[float, int] | None = None
    best_range: tuple[int, int] | None = None

    for s_idx in start_indices:
        cur_idx = s_idx
        total_dist = start_dists[s_idx]
        for st in leg_stops[1:]:
            s_lat = st.stop_lat
            s_lon = st.stop_lon
            dists_tail = [
                math.hypot((shape_pts[j][0] - s_lat) * scale_lat, (shape_pts[j][1] - s_lon) * scale_lon)
                for j in range(cur_idx, n)
            ]
            best_offset: int | None = None
            tail_len = len(dists_tail)
            for off, d in enumerate(dists_tail):
                if d <= 100.0:
                    left_ok = off == 0 or d <= dists_tail[off - 1]
                    right_ok = off == tail_len - 1 or d <= dists_tail[off + 1]
                    if left_ok and right_ok:
                        best_offset = off
                        break
            if best_offset is None:
                best_offset = min(range(tail_len), key=lambda off: dists_tail[off])
            total_dist += dists_tail[best_offset]
            cur_idx += best_offset

        score = (total_dist, cur_idx - s_idx)
        if best_score is None or score < best_score:
            best_score = score
            best_range = (s_idx, cur_idx)

    if best_range is None:
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    start_idx, end_idx = best_range
    if (
        end_idx <= start_idx
        or haversine_meters(shape_pts[start_idx][0], shape_pts[start_idx][1], from_stop.stop_lat, from_stop.stop_lon) > 500.0
        or haversine_meters(shape_pts[end_idx][0], shape_pts[end_idx][1], to_stop.stop_lat, to_stop.stop_lon) > 500.0
    ):
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    clipped = [[shape_pts[i][0], shape_pts[i][1]] for i in range(start_idx, end_idx + 1)]
    if haversine_meters(from_stop.stop_lat, from_stop.stop_lon, clipped[0][0], clipped[0][1]) > 5.0:
        clipped.insert(0, [from_stop.stop_lat, from_stop.stop_lon])
    if haversine_meters(to_stop.stop_lat, to_stop.stop_lon, clipped[-1][0], clipped[-1][1]) > 5.0:
        clipped.append([to_stop.stop_lat, to_stop.stop_lon])
    return clipped


def _enrich_itineraries_geometry(
    conn: sqlite3.Connection,
    itineraries: list[Itinerary],
) -> list[Itinerary]:
    """Attach clipped GTFS polylines and ordered stops to top-ranked transit legs."""
    trip_shape_cache: dict[str, str] = {}
    shape_pts_cache: dict[str, list[tuple[float, float]]] = {}
    enriched_itineraries: list[Itinerary] = []

    for itinerary in itineraries:
        new_legs: list[ItineraryLeg] = []
        for leg in itinerary.legs:
            if not isinstance(leg, TransitLeg):
                new_legs.append(leg)
                continue

            stops = _load_leg_stops(conn, leg)
            if leg.trip_id not in trip_shape_cache:
                row = conn.execute(
                    "SELECT shape_id FROM trips WHERE trip_id = ?",
                    (leg.trip_id,),
                ).fetchone()
                trip_shape_cache[leg.trip_id] = str(row["shape_id"] or "").strip() if row else ""
            shape_id = trip_shape_cache[leg.trip_id]

            shape_pts: list[tuple[float, float]] = []
            if shape_id:
                if shape_id not in shape_pts_cache:
                    shape_rows = conn.execute(
                        """
                        SELECT shape_pt_lat, shape_pt_lon
                        FROM shapes
                        WHERE shape_id = ?
                        ORDER BY shape_pt_sequence ASC
                        """,
                        (shape_id,),
                    ).fetchall()
                    shape_pts_cache[shape_id] = [
                        (float(r["shape_pt_lat"]), float(r["shape_pt_lon"])) for r in shape_rows
                    ]
                shape_pts = shape_pts_cache[shape_id]

            if len(stops) >= 2:
                polyline = _clip_shape_to_stops(shape_pts, stops) if shape_pts else [
                    [s.stop_lat, s.stop_lon] for s in stops
                ]
            else:
                polyline = [
                    [leg.from_stop.stop_lat, leg.from_stop.stop_lon],
                    [leg.to_stop.stop_lat, leg.to_stop.stop_lon],
                ]

            new_legs.append(leg.model_copy(update={"stops": stops, "polyline": polyline}))

        enriched_itineraries.append(itinerary.model_copy(update={"legs": new_legs}))

    return enriched_itineraries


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
    orig_ids = list(orig_map.keys())
    dest_ids = list(dest_map.keys())
    orig_ph = ", ".join("?" for _ in orig_ids)
    dest_ph = ", ".join("?" for _ in dest_ids)
    svc_ph = ", ".join("?" for _ in active_service_ids)

    dep_clause = (
        "st_orig.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_orig.departure_seconds >= ?"
    )
    dep_params: tuple[int, ...] = (
        (departure_seconds, window_end_seconds)
        if window_end_seconds is not None
        else (departure_seconds,)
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
        (*orig_ids, *dest_ids, *dep_params, *active_service_ids),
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

        arr_sec = int(row["arr_sec"])
        final_arr_sec = arr_sec + egress_walk_sec
        total_walk_m = (orig_walk_m if has_access_walk else 0.0) + (dest_walk_m if has_egress_walk else 0.0)
        route_id = str(row["route_id"])
        trip_id = str(row["trip_id"])
        rank_key = (final_arr_sec, total_walk_m, dep_sec, trip_id)

        existing = best_by_route.get(route_id)
        if existing is not None and rank_key >= (existing[0], existing[1], existing[2], existing[3]):
            continue

        transit_leg = TransitLeg(
            route_id=route_id,
            route_short_name=str(row["route_short_name"]),
            route_color=str(row["route_color"] or "2563EB"),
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

    stop_rows = conn.execute(
        """
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        """
    ).fetchall()
    stops_by_id = {str(row["stop_id"]): _row_to_stop(row) for row in stop_rows}
    all_stops_list = list(stops_by_id.values())

    orig_map = {s.stop_id: (s, dist) for s, dist in origin_candidates}
    dest_map = {s.stop_id: (s, dist) for s, dist in dest_candidates}
    orig_ids = list(orig_map.keys())
    dest_ids = list(dest_map.keys())
    orig_id_set = set(orig_ids)
    dest_id_set = set(dest_ids)
    orig_ph = ", ".join("?" for _ in orig_ids)
    dest_ph = ", ".join("?" for _ in dest_ids)
    svc_ph = ", ".join("?" for _ in active_service_ids)

    dep_clause = (
        "st_o.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_o.departure_seconds >= ?"
    )
    dep_params: tuple[int, ...] = (
        (departure_seconds, window_end_seconds)
        if window_end_seconds is not None
        else (departure_seconds,)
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
        (*orig_ids, *dep_params, *active_service_ids),
    ).fetchall()

    # Keep earliest arrival per (mid_stop_id, route_id_1), breaking ties by shorter access walk.
    best_leg1: dict[tuple[str, str], tuple[int, float, sqlite3.Row]] = {}
    for row in leg1_rows:
        orig_id = str(row["orig_stop_id"])
        mid_stop_id = str(row["mid_stop_id"])
        if mid_stop_id == orig_id or mid_stop_id == display_dest.stop_id or mid_stop_id in dest_id_set:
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

    best_transfers: dict[tuple[str, str], tuple[int, float, float, float, str, sqlite3.Row]] = {}
    nearby_cache: dict[str, list[tuple[str, float]]] = {}

    def _get_nearby_walk_stops(mid_stop: StopBase) -> list[tuple[str, float]]:
        cached = nearby_cache.get(mid_stop.stop_id)
        if cached is not None:
            return cached
        found: list[tuple[str, float]] = []
        m_lat, m_lon = mid_stop.stop_lat, mid_stop.stop_lon
        for cand_stop in all_stops_list:
            cand_id = cand_stop.stop_id
            if cand_id in orig_id_set or cand_id in dest_id_set or cand_id == mid_stop.stop_id:
                continue
            if abs(m_lat - cand_stop.stop_lat) > _WALK_LAT_DEG or abs(m_lon - cand_stop.stop_lon) > _WALK_LON_DEG:
                continue
            distance = haversine_meters(m_lat, m_lon, cand_stop.stop_lat, cand_stop.stop_lon)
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
            best_transfers[key] = (earliest_board_2, total_w, transfer_walk_m, access_walk_m, mid_stop_id, leg1_row)

    for (mid_stop_id, route_id_1), (arr_1, access_walk_m, leg1_row) in best_leg1.items():
        mid_stop = stops_by_id.get(mid_stop_id)
        if mid_stop is None:
            continue
        _consider_transfer(
            board_stop_id=mid_stop_id,
            route_id_1=route_id_1,
            earliest_board_2=arr_1 + MIN_TRANSFER_BUFFER_SECONDS,
            transfer_walk_m=0.0,
            access_walk_m=access_walk_m,
            mid_stop_id=mid_stop_id,
            leg1_row=leg1_row,
        )
        for cand_id, distance in _get_nearby_walk_stops(mid_stop):
            walk_seconds = math.ceil(distance / WALK_SPEED_MPS)
            _consider_transfer(
                board_stop_id=cand_id,
                route_id_1=route_id_1,
                earliest_board_2=arr_1 + walk_seconds + MIN_TRANSFER_BUFFER_SECONDS,
                transfer_walk_m=distance,
                access_walk_m=access_walk_m,
                mid_stop_id=mid_stop_id,
                leg1_row=leg1_row,
            )

    if not best_transfers:
        return []

    transfers_by_stop: dict[str, list[tuple[str, int, float, float, str, sqlite3.Row]]] = {}
    global_min_board: int | None = None
    for (board_stop_id, route_id_1), (eb, _, tx_walk_m, access_walk_m, mid_id, l1_row) in best_transfers.items():
        transfers_by_stop.setdefault(board_stop_id, []).append(
            (route_id_1, eb, tx_walk_m, access_walk_m, mid_id, l1_row)
        )
        if global_min_board is None or eb < global_min_board:
            global_min_board = eb

    assert global_min_board is not None
    dest_clause = (
        "st_d.departure_seconds BETWEEN ? AND ?"
        if window_end_seconds is not None
        else "st_d.departure_seconds >= ?"
    )
    dest_params: tuple[int, ...] = (
        (global_min_board, window_end_seconds + 5400)
        if window_end_seconds is not None
        else (global_min_board,)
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
        (*dest_ids, *dest_params, global_min_board, *active_service_ids),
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
        arr_2 = int(l2_row["arr_sec"])
        final_arr_sec = arr_2 + egress_walk_sec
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
                route_color=str(l1_row["route_color"] or "2563EB"),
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
                route_color=str(l2_row["route_color"] or "2563EB"),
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

    reference_dt = now_dt or datetime.now()
    service_date = parse_service_date(date_str, reference_dt)
    departure_seconds = parse_departure_time(departure_time, reference_dt)

    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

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
            stops_by_id = {str(row["stop_id"]): _row_to_stop(row) for row in stop_rows}

        if origin_stop_id:
            if origin_stop_id not in stops_by_id:
                raise StopNotFoundError(f"Origin stop not found: {origin_stop_id}")
            display_origin = stops_by_id[origin_stop_id]
            origin_candidates = find_nearby_candidate_stops(
                conn,
                display_origin.stop_lat,
                display_origin.stop_lon,
                exact_stop=display_origin,
                max_stops=MAX_DIRECT_CANDIDATE_STOPS,
            )
            origin_transfer_candidates = find_nearby_candidate_stops(
                conn,
                display_origin.stop_lat,
                display_origin.stop_lon,
                exact_stop=display_origin,
                max_stops=MAX_TRANSFER_CANDIDATE_STOPS,
            )
        else:
            assert origin_lat is not None and origin_lon is not None
            display_origin = StopBase(
                stop_id="PLACE_ORIGIN",
                stop_code=None,
                stop_name=(origin_name or "Origin").strip() or "Origin",
                stop_name_en=None,
                stop_lat=origin_lat,
                stop_lon=origin_lon,
            )
            origin_candidates = find_nearby_candidate_stops(
                conn,
                origin_lat,
                origin_lon,
                max_stops=MAX_DIRECT_CANDIDATE_STOPS,
            )
            origin_transfer_candidates = find_nearby_candidate_stops(
                conn,
                origin_lat,
                origin_lon,
                max_stops=MAX_TRANSFER_CANDIDATE_STOPS,
            )

        if destination_stop_id:
            if destination_stop_id not in stops_by_id:
                raise StopNotFoundError(f"Destination stop not found: {destination_stop_id}")
            display_dest = stops_by_id[destination_stop_id]
            dest_candidates = find_nearby_candidate_stops(
                conn,
                display_dest.stop_lat,
                display_dest.stop_lon,
                exact_stop=display_dest,
                max_stops=MAX_DIRECT_CANDIDATE_STOPS,
            )
            dest_transfer_candidates = find_nearby_candidate_stops(
                conn,
                display_dest.stop_lat,
                display_dest.stop_lon,
                exact_stop=display_dest,
                max_stops=MAX_TRANSFER_CANDIDATE_STOPS,
            )
        else:
            assert destination_lat is not None and destination_lon is not None
            display_dest = StopBase(
                stop_id="PLACE_DEST",
                stop_code=None,
                stop_name=(destination_name or "Destination").strip() or "Destination",
                stop_name_en=None,
                stop_lat=destination_lat,
                stop_lon=destination_lon,
            )
            dest_candidates = find_nearby_candidate_stops(
                conn,
                destination_lat,
                destination_lon,
                max_stops=MAX_DIRECT_CANDIDATE_STOPS,
            )
            dest_transfer_candidates = find_nearby_candidate_stops(
                conn,
                destination_lat,
                destination_lon,
                max_stops=MAX_TRANSFER_CANDIDATE_STOPS,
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
        itineraries = _enrich_itineraries_geometry(conn, itineraries)
    return PlanResponse(origin=display_origin, destination=display_dest, itineraries=itineraries)
