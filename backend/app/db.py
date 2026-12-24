"""SQLite connection management, schema initialization, and GTFS time helpers."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
import re
import sqlite3

from app.config import settings

SECONDS_PER_DAY = 86_400
AFTER_MIDNIGHT_WINDOW_END_HOUR = 4

# Matches Python date.weekday() ordering: 0=Monday .. 6=Sunday
WEEKDAY_COLUMNS: tuple[str, ...] = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

_GTFS_TIME_PATTERN = re.compile(r"^\d+:\d{2}:\d{2}$")

DROP_TABLES_SQL = """
DROP TABLE IF EXISTS stop_times;
DROP TABLE IF EXISTS trips;
DROP TABLE IF EXISTS shapes;
DROP TABLE IF EXISTS calendar;
DROP TABLE IF EXISTS routes;
DROP TABLE IF EXISTS stops;
"""

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stops (
    stop_id TEXT PRIMARY KEY,
    stop_code TEXT,
    stop_name TEXT NOT NULL,
    stop_name_en TEXT,
    stop_lat REAL NOT NULL,
    stop_lon REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_stops_lat_lon ON stops (stop_lat, stop_lon);
CREATE INDEX IF NOT EXISTS idx_stops_code ON stops (stop_code);

CREATE TABLE IF NOT EXISTS routes (
    route_id TEXT PRIMARY KEY,
    agency_id TEXT,
    route_short_name TEXT NOT NULL,
    route_long_name TEXT,
    route_long_name_en TEXT,
    route_type INTEGER DEFAULT 3,
    route_color TEXT DEFAULT '2563EB'
);

CREATE INDEX IF NOT EXISTS idx_routes_short_name ON routes (route_short_name);

CREATE TABLE IF NOT EXISTS calendar (
    service_id TEXT PRIMARY KEY,
    sunday INTEGER NOT NULL,
    monday INTEGER NOT NULL,
    tuesday INTEGER NOT NULL,
    wednesday INTEGER NOT NULL,
    thursday INTEGER NOT NULL,
    friday INTEGER NOT NULL,
    saturday INTEGER NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    trip_id TEXT PRIMARY KEY,
    route_id TEXT NOT NULL REFERENCES routes(route_id),
    service_id TEXT NOT NULL REFERENCES calendar(service_id),
    trip_headsign TEXT,
    trip_headsign_en TEXT,
    direction_id INTEGER DEFAULT 0,
    shape_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_trips_route ON trips (route_id);
CREATE INDEX IF NOT EXISTS idx_trips_service ON trips (service_id);

CREATE TABLE IF NOT EXISTS stop_times (
    trip_id TEXT NOT NULL REFERENCES trips(trip_id),
    arrival_seconds INTEGER NOT NULL,
    departure_seconds INTEGER NOT NULL,
    arrival_time TEXT NOT NULL,
    departure_time TEXT NOT NULL,
    stop_id TEXT NOT NULL REFERENCES stops(stop_id),
    stop_sequence INTEGER NOT NULL,
    PRIMARY KEY (trip_id, stop_sequence)
);

CREATE INDEX IF NOT EXISTS idx_stop_times_stop_dep ON stop_times (stop_id, departure_seconds);

CREATE TABLE IF NOT EXISTS shapes (
    shape_id TEXT NOT NULL,
    shape_pt_lat REAL NOT NULL,
    shape_pt_lon REAL NOT NULL,
    shape_pt_sequence INTEGER NOT NULL,
    PRIMARY KEY (shape_id, shape_pt_sequence)
);
"""


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve an explicit SQLite path or default to the configured DB path."""
    if db_path is None:
        return settings.resolved_db_path
    return Path(db_path).resolve()


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with Row access and foreign-key enforcement."""
    resolved = resolve_db_path(db_path)
    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a transactional SQLite connection and always close it on exit."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        # Explicit close prevents lingering Windows file locks on SQLite DB files.
        conn.close()


def init_db(db_path: Path | str | None = None, *, reset: bool = False) -> Path:
    """Create the database file, normalized GTFS tables, and query indexes."""
    resolved = resolve_db_path(db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)

    conn = get_connection(resolved)
    try:
        if reset:
            conn.executescript(DROP_TABLES_SQL)
        conn.executescript(SCHEMA_SQL)
        # executescript resets connection state/transactions in sqlite3, so re-enable FKs.
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.commit()
    finally:
        conn.close()

    return resolved


def get_active_service_ids(conn: sqlite3.Connection, service_date: date) -> list[str]:
    """Return service IDs active on the given calendar date."""
    weekday_column = WEEKDAY_COLUMNS[service_date.weekday()]
    date_key = service_date.strftime("%Y%m%d")
    rows = conn.execute(
        f"""
        SELECT service_id
        FROM calendar
        WHERE start_date <= ? AND end_date >= ? AND {weekday_column} = 1
        ORDER BY service_id
        """,
        (date_key, date_key),
    ).fetchall()
    return [str(row["service_id"]) for row in rows]


def parse_gtfs_time_to_seconds(time_str: str) -> int:
    """Parse a GTFS HH:MM:SS string (including HH >= 24) into seconds since 00:00:00."""
    if not isinstance(time_str, str):
        raise ValueError("GTFS time must be a string in HH:MM:SS format.")

    cleaned = time_str.strip()
    if not _GTFS_TIME_PATTERN.match(cleaned):
        raise ValueError(f"Invalid GTFS time format: {time_str!r}")

    hours_str, minutes_str, seconds_str = cleaned.split(":")
    hours = int(hours_str)
    minutes = int(minutes_str)
    seconds = int(seconds_str)

    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"Minutes and seconds must be < 60 in GTFS time: {time_str!r}")

    return hours * 3600 + minutes * 60 + seconds


def format_seconds_to_gtfs_time(total_seconds: int) -> str:
    """Format non-negative seconds into HH:MM:SS, preserving hours >= 24."""
    if isinstance(total_seconds, bool) or not isinstance(total_seconds, int) or total_seconds < 0:
        raise ValueError("total_seconds must be a non-negative integer.")

    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def is_after_midnight_window(dt: datetime) -> bool:
    """Return True when local time is in 00:00:00–03:59:59 (previous-day >=24:00 trips apply)."""
    return dt.hour < AFTER_MIDNIGHT_WINDOW_END_HOUR


def datetime_to_service_seconds(dt: datetime) -> int:
    """Convert a datetime's wall-clock time-of-day to seconds since midnight."""
    return dt.hour * 3600 + dt.minute * 60 + dt.second


def compute_minutes_until(
    departure_seconds: int,
    current_seconds: int,
    *,
    from_previous_day: bool = False,
) -> int:
    """Compute whole minutes until departure, normalizing previous-day >=24:00 trips."""
    # Previous service day trips encode after-midnight times as 86400+.
    effective_dep = departure_seconds - SECONDS_PER_DAY if from_previous_day else departure_seconds
    return (effective_dep - current_seconds) // 60
