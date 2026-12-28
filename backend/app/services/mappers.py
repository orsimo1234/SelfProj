"""Shared SQLite row-to-model mappers, stop lookups, and DB path guards."""

from pathlib import Path
import sqlite3

from app.db import resolve_db_path
from app.models import RouteSummary, StopBase

DEFAULT_ROUTE_COLOR = "2563EB"


class DatabaseNotInitializedError(Exception):
    """Raised when a read endpoint is called before the SQLite database file exists."""


def require_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve and verify the SQLite DB file exists, raising DatabaseNotInitializedError."""
    resolved = resolve_db_path(db_path)
    if not resolved.exists():
        raise DatabaseNotInitializedError(f"Database file not found: {resolved}")
    return resolved


def row_to_stop(row: sqlite3.Row) -> StopBase:
    """Map a SQLite stops row to StopBase."""
    return StopBase(
        stop_id=str(row["stop_id"]),
        stop_code=row["stop_code"],
        stop_name=str(row["stop_name"]),
        stop_name_en=row["stop_name_en"],
        stop_lat=float(row["stop_lat"]),
        stop_lon=float(row["stop_lon"]),
    )


def row_to_route(row: sqlite3.Row) -> RouteSummary:
    """Map a SQLite routes row to RouteSummary."""
    return RouteSummary(
        route_id=str(row["route_id"]),
        agency_id=row["agency_id"],
        route_short_name=str(row["route_short_name"]),
        route_long_name=row["route_long_name"],
        route_long_name_en=row["route_long_name_en"],
        route_type=int(row["route_type"]),
        route_color=str(row["route_color"] or DEFAULT_ROUTE_COLOR),
    )


def get_stop_by_id(conn: sqlite3.Connection, stop_id: str) -> StopBase | None:
    """Fetch a single stop by stop_id or return None if missing."""
    row = conn.execute(
        """
        SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
        FROM stops
        WHERE stop_id = ?
        """,
        (stop_id,),
    ).fetchone()
    return row_to_stop(row) if row is not None else None
