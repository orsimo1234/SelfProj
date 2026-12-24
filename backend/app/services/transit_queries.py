"""Indexed SQLite query services for viewport stops and transit search."""

from pathlib import Path
import sqlite3

from app.config import settings
from app.db import db_session, resolve_db_path
from app.models import RouteSummary, SearchResponse, StopBase, ViewportQuery, ViewportStopsResponse


class DatabaseNotInitializedError(Exception):
    """Raised when a read endpoint is called before the SQLite database file exists."""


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

    return SearchResponse(
        stops=[_row_to_stop(row) for row in stop_rows],
        routes=[_row_to_route(row) for row in route_rows],
    )
