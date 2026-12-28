"""Indexed SQLite query services for viewport stops and transit search."""

from pathlib import Path
import sqlite3

from app.config import settings
from app.db import db_session, resolve_db_path
from app.models import (
    RouteDetailResponse,
    RouteDirectionDetail,
    RouteSummary,
    SearchResponse,
    StopBase,
    ViewportQuery,
    ViewportStopsResponse,
)
from app.services.geocoding import normalize_search_tokens, tokens_match_hebrew


class DatabaseNotInitializedError(Exception):
    """Raised when a read endpoint is called before the SQLite database file exists."""


class RouteNotFoundError(Exception):
    """Raised when a requested route_id does not exist in SQLite."""


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_stop(row: sqlite3.Row) -> StopBase:
    return StopBase(
        stop_id=str(row["stop_id"]),
        stop_code=row["stop_code"],
        stop_name=str(row["stop_name"]),
        stop_name_en=row["stop_name_en"],
        stop_lat=float(row["stop_lat"]),
        stop_lon=float(row["stop_lon"]),
    )


def _row_to_route(row: sqlite3.Row) -> RouteSummary:
    return RouteSummary(
        route_id=str(row["route_id"]),
        agency_id=row["agency_id"],
        route_short_name=str(row["route_short_name"]),
        route_long_name=row["route_long_name"],
        route_long_name_en=row["route_long_name_en"],
        route_type=int(row["route_type"]),
        route_color=str(row["route_color"] or "2563EB"),
    )


def get_stops_in_viewport(
    query: ViewportQuery,
    *,
    min_stop_zoom: int | None = None,
    max_viewport_stops: int | None = None,
    db_path: Path | str | None = None,
) -> ViewportStopsResponse:
    """Fetch bounded stops inside the map viewport with zoom guard and marker cap."""
    effective_min_zoom = settings.min_stop_zoom if min_stop_zoom is None else min_stop_zoom
    effective_max_stops = settings.max_viewport_stops if max_viewport_stops is None else max_viewport_stops

    if query.zoom < effective_min_zoom:
        return ViewportStopsResponse(stops=[], count=0, truncated=False, zoom_too_low=True)

    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

    effective_limit = min(query.limit, effective_max_stops)
    with db_session(resolved) as conn:
        # Query limit + 1 to detect truncation without a separate COUNT(*) scan.
        rows = conn.execute(
            """
            SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
            FROM stops
            WHERE stop_lat BETWEEN ? AND ?
              AND stop_lon BETWEEN ? AND ?
            ORDER BY stop_id
            LIMIT ?
            """,
            (query.min_lat, query.max_lat, query.min_lon, query.max_lon, effective_limit + 1),
        ).fetchall()

    truncated = len(rows) > effective_limit
    stops = [_row_to_stop(row) for row in rows[:effective_limit]]
    return ViewportStopsResponse(
        stops=stops,
        count=len(stops),
        truncated=truncated,
        zoom_too_low=False,
    )


def search_transit(
    query_text: str,
    *,
    limit: int = 15,
    db_path: Path | str | None = None,
) -> SearchResponse:
    """Search stops and routes by Hebrew/English name, stop code, or route number."""
    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

    cleaned = query_text.strip()
    escaped = _escape_like(cleaned)
    prefix_pattern = f"{escaped}%"
    contains_pattern = f"%{escaped}%"

    with db_session(resolved) as conn:
        stop_rows = conn.execute(
            """
            SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
            FROM stops
            WHERE stop_name LIKE ? ESCAPE '\\'
               OR COALESCE(stop_name_en, '') LIKE ? ESCAPE '\\'
               OR COALESCE(stop_code, '') LIKE ? ESCAPE '\\'
            ORDER BY
                CASE
                    WHEN stop_code = ? THEN 0
                    WHEN COALESCE(stop_code, '') LIKE ? ESCAPE '\\'
                      OR stop_name LIKE ? ESCAPE '\\'
                      OR COALESCE(stop_name_en, '') LIKE ? ESCAPE '\\' THEN 1
                    ELSE 2
                END,
                stop_name ASC
            LIMIT ?
            """,
            (
                contains_pattern,
                contains_pattern,
                contains_pattern,
                cleaned,
                prefix_pattern,
                prefix_pattern,
                prefix_pattern,
                limit,
            ),
        ).fetchall()

        route_rows = conn.execute(
            """
            SELECT route_id, agency_id, route_short_name, route_long_name,
                   route_long_name_en, route_type, route_color
            FROM routes
            WHERE route_short_name LIKE ? ESCAPE '\\'
               OR COALESCE(route_long_name, '') LIKE ? ESCAPE '\\'
               OR COALESCE(route_long_name_en, '') LIKE ? ESCAPE '\\'
            ORDER BY
                CASE
                    WHEN route_short_name = ? THEN 0
                    WHEN route_short_name LIKE ? ESCAPE '\\' THEN 1
                    WHEN COALESCE(route_long_name, '') LIKE ? ESCAPE '\\'
                      OR COALESCE(route_long_name_en, '') LIKE ? ESCAPE '\\' THEN 2
                    ELSE 3
                END,
                route_short_name ASC
            LIMIT ?
            """,
            (
                contains_pattern,
                contains_pattern,
                contains_pattern,
                cleaned,
                prefix_pattern,
                prefix_pattern,
                prefix_pattern,
                limit,
            ),
        ).fetchall()

        stops = [_row_to_stop(row) for row in stop_rows]

        # Hebrew prefix-tolerant fallback (e.g. "המכון הטכנולוגי בחולון" -> matches "מכון טכנולוגי חולון").
        # Only run when raw input contains word chars (preserves literal '%' wildcard behavior).
        query_tokens = normalize_search_tokens(cleaned)
        if query_tokens and len(stops) < limit:
            seen_ids = {s.stop_id for s in stops}
            all_stops = conn.execute(
                """
                SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
                FROM stops
                ORDER BY stop_name ASC
                """
            ).fetchall()
            for row in all_stops:
                sid = str(row["stop_id"])
                if sid in seen_ids:
                    continue
                combined = f"{row['stop_name']} {row['stop_name_en'] or ''} {row['stop_code'] or ''}"
                if tokens_match_hebrew(cleaned, combined):
                    stops.append(_row_to_stop(row))
                    seen_ids.add(sid)
                    if len(stops) >= limit:
                        break

    return SearchResponse(
        stops=stops,
        routes=[_row_to_route(row) for row in route_rows],
    )


def get_route_detail(
    route_id: str,
    *,
    db_path: Path | str | None = None,
) -> RouteDetailResponse:
    """Return route metadata, ordered stops per direction, and polyline coordinates."""
    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

    with db_session(resolved) as conn:
        route_row = conn.execute(
            """
            SELECT route_id, agency_id, route_short_name, route_long_name,
                   route_long_name_en, route_type, route_color
            FROM routes
            WHERE route_id = ?
            """,
            (route_id,),
        ).fetchone()
        if route_row is None:
            raise RouteNotFoundError(f"Route not found: {route_id}")

        direction_rows = conn.execute(
            """
            SELECT DISTINCT direction_id
            FROM trips
            WHERE route_id = ?
            ORDER BY direction_id ASC
            """,
            (route_id,),
        ).fetchall()

        directions: list[RouteDirectionDetail] = []
        for dir_row in direction_rows:
            direction_id = int(dir_row["direction_id"])
            # Pick a deterministic representative trip favoring shaped, longest variants.
            rep_trip = conn.execute(
                """
                SELECT t.trip_id, t.trip_headsign, t.trip_headsign_en, t.shape_id,
                       COUNT(st.stop_sequence) AS stop_count
                FROM trips t
                LEFT JOIN stop_times st ON st.trip_id = t.trip_id
                WHERE t.route_id = ? AND t.direction_id = ?
                GROUP BY t.trip_id
                ORDER BY (t.shape_id IS NOT NULL AND t.shape_id != '') DESC,
                         stop_count DESC,
                         t.trip_id ASC
                LIMIT 1
                """,
                (route_id, direction_id),
            ).fetchone()
            if rep_trip is None:
                continue

            stop_rows = conn.execute(
                """
                SELECT s.stop_id, s.stop_code, s.stop_name, s.stop_name_en,
                       s.stop_lat, s.stop_lon
                FROM stop_times st
                JOIN stops s ON s.stop_id = st.stop_id
                WHERE st.trip_id = ?
                ORDER BY st.stop_sequence ASC
                """,
                (rep_trip["trip_id"],),
            ).fetchall()
            ordered_stops = [_row_to_stop(row) for row in stop_rows]

            shape_id = (rep_trip["shape_id"] or "").strip()
            shape_rows: list[sqlite3.Row] = []
            if shape_id:
                shape_rows = conn.execute(
                    """
                    SELECT shape_pt_lat, shape_pt_lon
                    FROM shapes
                    WHERE shape_id = ?
                    ORDER BY shape_pt_sequence ASC
                    """,
                    (shape_id,),
                ).fetchall()

            if shape_rows:
                polyline = [[float(r["shape_pt_lat"]), float(r["shape_pt_lon"])] for r in shape_rows]
                polyline_source = "shape"
            else:
                # Fall back to ordered stop coordinates when no shape geometry is present.
                polyline = [[stop.stop_lat, stop.stop_lon] for stop in ordered_stops]
                polyline_source = "stops"

            directions.append(
                RouteDirectionDetail(
                    direction_id=direction_id,
                    headsign=rep_trip["trip_headsign"],
                    headsign_en=rep_trip["trip_headsign_en"],
                    polyline=polyline,
                    polyline_source=polyline_source,
                    stops=ordered_stops,
                )
            )

    return RouteDetailResponse(
        route=_row_to_route(route_row),
        polyline=directions[0].polyline if directions else [],
        directions=directions,
    )
