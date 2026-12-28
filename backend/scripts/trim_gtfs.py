"""Standalone streaming Israeli MoT GTFS corridor trimmer -> local SQLite."""

import argparse
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
import csv
from datetime import datetime
import io
import os
from pathlib import Path
import sqlite3
import sys
import zipfile

# Allow running both as `python -m scripts.trim_gtfs` and `python scripts/trim_gtfs.py`.
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.db import WEEKDAY_COLUMNS, init_db, parse_gtfs_time_to_seconds, resolve_db_path

# Default Holon / Rishon LeZion / Tel Aviv corridor (OpenSpec Assumption A1).
DEFAULT_MIN_LAT = 31.94
DEFAULT_MAX_LAT = 32.12
DEFAULT_MIN_LON = 34.73
DEFAULT_MAX_LON = 34.86
BATCH_SIZE = 5000

_FALLBACK_ROUTE_COLORS: tuple[str, ...] = (
    "2563EB",
    "16A34A",
    "EA580C",
    "7C3AED",
    "0891B2",
    "DC2626",
    "0284C7",
    "4F46E5",
)


def _pick_route_color(raw_color: str | None, short_name: str) -> str:
    cleaned = (raw_color or "").strip().lstrip("#")
    if len(cleaned) in (3, 6):
        return cleaned.upper()
    digest = sum(ord(ch) for ch in short_name)
    return _FALLBACK_ROUTE_COLORS[digest % len(_FALLBACK_ROUTE_COLORS)]


def _find_zip_member(archive: zipfile.ZipFile, filename: str) -> str | None:
    """Locate a GTFS file at zip root or inside a single nested directory."""
    target_lower = filename.lower()
    for name in archive.namelist():
        normalized = name.replace("\\", "/")
        if normalized.endswith("/"):
            continue
        if normalized.lower() == target_lower or normalized.lower().endswith(f"/{target_lower}"):
            return name
    return None


def _has_gtfs_file(source: Path, filename: str) -> bool:
    """Return True if the GTFS directory or zip archive contains filename."""
    if source.is_dir():
        return (source / filename).is_file()
    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source, "r") as archive:
            return _find_zip_member(archive, filename) is not None
    return False


@contextmanager
def _open_gtfs_csv(source: Path, filename: str) -> Iterator[csv.DictReader[str]]:
    """Stream a GTFS CSV file (UTF-8 with optional BOM) from a directory or zip archive."""
    if source.is_dir():
        file_path = source / filename
        if not file_path.is_file():
            raise FileNotFoundError(f"Required GTFS file missing: {file_path}")
        with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
            yield csv.DictReader(handle)
        return

    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source, "r") as archive:
            member_name = _find_zip_member(archive, filename)
            if member_name is None:
                raise FileNotFoundError(f"Required GTFS file missing in zip: {filename}")
            with archive.open(member_name, "r") as raw_handle:
                with io.TextIOWrapper(raw_handle, encoding="utf-8-sig", newline="") as text_handle:
                    yield csv.DictReader(text_handle)
        return

    raise ValueError(f"GTFS source must be a directory or valid .zip archive: {source}")


def _flush_batch(conn: sqlite3.Connection, sql: str, batch: list[tuple[object, ...]]) -> int:
    """Execute a buffered batch insert and clear the buffer."""
    if not batch:
        return 0
    conn.executemany(sql, batch)
    inserted = len(batch)
    batch.clear()
    return inserted


def _safe_int(raw: str | None, default: int = 0) -> int:
    text = (raw or "").strip()
    if not text:
        return default
    return int(text)


def _synthesize_calendar_from_dates(
    source: Path,
    missing_service_ids: set[str],
) -> list[tuple[str, int, int, int, int, int, int, int, str, str]]:
    """Build synthetic calendar rows from calendar_dates.txt exception_type=1 entries."""
    if not missing_service_ids or not _has_gtfs_file(source, "calendar_dates.txt"):
        return []

    service_stats: dict[str, dict[str, object]] = {}
    with _open_gtfs_csv(source, "calendar_dates.txt") as reader:
        for row in reader:
            service_id = (row.get("service_id") or "").strip()
            if service_id not in missing_service_ids:
                continue
            if (row.get("exception_type") or "").strip() != "1":
                continue
            date_str = (row.get("date") or "").strip()
            try:
                parsed_date = datetime.strptime(date_str, "%Y%m%d").date()
            except ValueError:
                continue

            entry = service_stats.setdefault(
                service_id,
                {
                    "min_date": date_str,
                    "max_date": date_str,
                    "days": {col: 0 for col in WEEKDAY_COLUMNS},
                },
            )
            if date_str < str(entry["min_date"]):
                entry["min_date"] = date_str
            if date_str > str(entry["max_date"]):
                entry["max_date"] = date_str
            days = entry["days"]
            assert isinstance(days, dict)
            days[WEEKDAY_COLUMNS[parsed_date.weekday()]] = 1

    synthesized: list[tuple[str, int, int, int, int, int, int, int, str, str]] = []
    for service_id, entry in sorted(service_stats.items()):
        days = entry["days"]
        assert isinstance(days, dict)
        synthesized.append(
            (
                service_id,
                int(days["sunday"]),
                int(days["monday"]),
                int(days["tuesday"]),
                int(days["wednesday"]),
                int(days["thursday"]),
                int(days["friday"]),
                int(days["saturday"]),
                str(entry["min_date"]),
                str(entry["max_date"]),
            )
        )
    return synthesized


def trim_gtfs_to_sqlite(
    source: Path | str,
    output_path: Path | str | None = None,
    *,
    min_lat: float = DEFAULT_MIN_LAT,
    max_lat: float = DEFAULT_MAX_LAT,
    min_lon: float = DEFAULT_MIN_LON,
    max_lon: float = DEFAULT_MAX_LON,
) -> dict[str, int]:
    """Stream-filter a GTFS directory or zip archive into a corridor SQLite database."""
    source_path = Path(source).resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"GTFS source not found: {source_path}")
    if not (min_lat < max_lat and min_lon < max_lon):
        raise ValueError("Bounding box requires min_lat < max_lat and min_lon < max_lon.")

    target_db = resolve_db_path(output_path or settings.resolved_db_path)
    target_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = target_db.with_name(f"{target_db.name}.tmp")

    counts = {
        "stops": 0,
        "routes": 0,
        "calendar": 0,
        "trips": 0,
        "stop_times": 0,
        "shapes": 0,
    }

    init_db(tmp_db, reset=True)
    conn = sqlite3.connect(tmp_db)
    try:
        # Speed up bulk streaming load; integrity is verified before atomic swap.
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("PRAGMA synchronous = OFF;")
        conn.execute("PRAGMA journal_mode = MEMORY;")

        # Pass 1: Filter stops inside the corridor bounding box.
        kept_stop_ids: set[str] = set()
        stop_sql = """
            INSERT OR IGNORE INTO stops (stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        stop_batch: list[tuple[object, ...]] = []
        with _open_gtfs_csv(source_path, "stops.txt") as reader:
            for row in reader:
                stop_id = (row.get("stop_id") or "").strip()
                if not stop_id:
                    continue
                try:
                    lat = float((row.get("stop_lat") or "").strip())
                    lon = float((row.get("stop_lon") or "").strip())
                except ValueError:
                    continue
                if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
                    continue

                stop_code = (row.get("stop_code") or "").strip() or None
                stop_name = (row.get("stop_name") or "").strip() or stop_id
                stop_name_en = (row.get("stop_name_en") or "").strip() or None
                stop_batch.append((stop_id, stop_code, stop_name, stop_name_en, lat, lon))
                kept_stop_ids.add(stop_id)
                if len(stop_batch) >= BATCH_SIZE:
                    counts["stops"] += _flush_batch(conn, stop_sql, stop_batch)
        counts["stops"] += _flush_batch(conn, stop_sql, stop_batch)

        # Pass 2: Stream stop_times to find trips with >= 2 stops inside the corridor.
        trip_stop_counts: Counter[str] = Counter()
        with _open_gtfs_csv(source_path, "stop_times.txt") as reader:
            for row in reader:
                stop_id = (row.get("stop_id") or "").strip()
                if stop_id not in kept_stop_ids:
                    continue
                trip_id = (row.get("trip_id") or "").strip()
                if trip_id:
                    trip_stop_counts[trip_id] += 1
        candidate_trip_ids = {tid for tid, count in trip_stop_counts.items() if count >= 2}
        trip_stop_counts.clear()

        # Pass 3: Collect candidate trips and their referenced routes/services/shapes.
        kept_route_ids: set[str] = set()
        kept_service_ids: set[str] = set()
        trip_records: list[tuple[str, str, str, str | None, str | None, int, str | None]] = []
        with _open_gtfs_csv(source_path, "trips.txt") as reader:
            for row in reader:
                trip_id = (row.get("trip_id") or "").strip()
                if trip_id not in candidate_trip_ids:
                    continue
                route_id = (row.get("route_id") or "").strip()
                service_id = (row.get("service_id") or "").strip()
                if not route_id or not service_id:
                    continue
                headsign = (row.get("trip_headsign") or "").strip() or None
                headsign_en = (row.get("trip_headsign_en") or "").strip() or None
                direction_id = _safe_int(row.get("direction_id"), default=0)
                shape_id = (row.get("shape_id") or "").strip() or None
                trip_records.append(
                    (trip_id, route_id, service_id, headsign, headsign_en, direction_id, shape_id)
                )
                kept_route_ids.add(route_id)
                kept_service_ids.add(service_id)

        # Pass 4: Load referenced routes, calendar, and optional calendar_dates fallback.
        inserted_route_ids: set[str] = set()
        route_sql = """
            INSERT OR IGNORE INTO routes (
                route_id, agency_id, route_short_name, route_long_name, route_long_name_en,
                route_type, route_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        route_batch: list[tuple[object, ...]] = []
        with _open_gtfs_csv(source_path, "routes.txt") as reader:
            for row in reader:
                route_id = (row.get("route_id") or "").strip()
                if route_id not in kept_route_ids:
                    continue
                agency_id = (row.get("agency_id") or "").strip() or None
                short_name = (row.get("route_short_name") or "").strip() or route_id
                long_name = (row.get("route_long_name") or "").strip() or None
                long_name_en = (row.get("route_long_name_en") or "").strip() or None
                route_type = _safe_int(row.get("route_type"), default=3)
                route_color = _pick_route_color(row.get("route_color"), short_name)
                route_batch.append(
                    (route_id, agency_id, short_name, long_name, long_name_en, route_type, route_color)
                )
                inserted_route_ids.add(route_id)
                if len(route_batch) >= BATCH_SIZE:
                    counts["routes"] += _flush_batch(conn, route_sql, route_batch)
        counts["routes"] += _flush_batch(conn, route_sql, route_batch)

        inserted_service_ids: set[str] = set()
        calendar_sql = """
            INSERT OR IGNORE INTO calendar (
                service_id, sunday, monday, tuesday, wednesday, thursday, friday, saturday,
                start_date, end_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        calendar_batch: list[tuple[object, ...]] = []
        if _has_gtfs_file(source_path, "calendar.txt"):
            with _open_gtfs_csv(source_path, "calendar.txt") as reader:
                for row in reader:
                    service_id = (row.get("service_id") or "").strip()
                    if service_id not in kept_service_ids:
                        continue
                    start_date = (row.get("start_date") or "").strip()
                    end_date = (row.get("end_date") or "").strip()
                    if not start_date or not end_date:
                        continue
                    calendar_batch.append(
                        (
                            service_id,
                            _safe_int(row.get("sunday")),
                            _safe_int(row.get("monday")),
                            _safe_int(row.get("tuesday")),
                            _safe_int(row.get("wednesday")),
                            _safe_int(row.get("thursday")),
                            _safe_int(row.get("friday")),
                            _safe_int(row.get("saturday")),
                            start_date,
                            end_date,
                        )
                    )
                    inserted_service_ids.add(service_id)
                    if len(calendar_batch) >= BATCH_SIZE:
                        counts["calendar"] += _flush_batch(conn, calendar_sql, calendar_batch)
            counts["calendar"] += _flush_batch(conn, calendar_sql, calendar_batch)

        missing_services = kept_service_ids - inserted_service_ids
        synthesized_rows = _synthesize_calendar_from_dates(source_path, missing_services)
        if synthesized_rows:
            conn.executemany(calendar_sql, synthesized_rows)
            counts["calendar"] += len(synthesized_rows)
            inserted_service_ids.update(row[0] for row in synthesized_rows)

        # Pass 5: Insert only referentially valid trips.
        trip_sql = """
            INSERT OR IGNORE INTO trips (
                trip_id, route_id, service_id, trip_headsign, trip_headsign_en,
                direction_id, shape_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        valid_trips: list[tuple[object, ...]] = []
        final_trip_ids: set[str] = set()
        final_shape_ids: set[str] = set()
        for record in trip_records:
            trip_id, route_id, service_id, *_rest, shape_id = record
            if route_id not in inserted_route_ids or service_id not in inserted_service_ids:
                continue
            valid_trips.append(record)
            final_trip_ids.add(trip_id)
            if shape_id:
                final_shape_ids.add(shape_id)
        if valid_trips:
            conn.executemany(trip_sql, valid_trips)
            counts["trips"] = len(valid_trips)
        trip_records.clear()
        valid_trips.clear()

        # Pass 6: Stream stop_times for kept trips & stops in batches.
        stop_time_sql = """
            INSERT OR IGNORE INTO stop_times (
                trip_id, arrival_seconds, departure_seconds, arrival_time, departure_time,
                stop_id, stop_sequence
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        stop_time_batch: list[tuple[object, ...]] = []
        with _open_gtfs_csv(source_path, "stop_times.txt") as reader:
            for row in reader:
                trip_id = (row.get("trip_id") or "").strip()
                if trip_id not in final_trip_ids:
                    continue
                stop_id = (row.get("stop_id") or "").strip()
                if stop_id not in kept_stop_ids:
                    continue
                raw_arr = (row.get("arrival_time") or "").strip()
                raw_dep = (row.get("departure_time") or "").strip()
                if not raw_arr and not raw_dep:
                    continue
                arr_time = raw_arr or raw_dep
                dep_time = raw_dep or raw_arr
                try:
                    arr_sec = parse_gtfs_time_to_seconds(arr_time)
                    dep_sec = parse_gtfs_time_to_seconds(dep_time)
                    stop_seq = int((row.get("stop_sequence") or "").strip())
                except ValueError:
                    continue
                stop_time_batch.append((trip_id, arr_sec, dep_sec, arr_time, dep_time, stop_id, stop_seq))
                if len(stop_time_batch) >= BATCH_SIZE:
                    counts["stop_times"] += _flush_batch(conn, stop_time_sql, stop_time_batch)
        counts["stop_times"] += _flush_batch(conn, stop_time_sql, stop_time_batch)

        # Pass 7: Stream optional shapes.txt for kept trips.
        if final_shape_ids and _has_gtfs_file(source_path, "shapes.txt"):
            shape_sql = """
                INSERT OR IGNORE INTO shapes (shape_id, shape_pt_lat, shape_pt_lon, shape_pt_sequence)
                VALUES (?, ?, ?, ?)
            """
            shape_batch: list[tuple[object, ...]] = []
            with _open_gtfs_csv(source_path, "shapes.txt") as reader:
                for row in reader:
                    shape_id = (row.get("shape_id") or "").strip()
                    if shape_id not in final_shape_ids:
                        continue
                    try:
                        pt_lat = float((row.get("shape_pt_lat") or "").strip())
                        pt_lon = float((row.get("shape_pt_lon") or "").strip())
                        pt_seq = int((row.get("shape_pt_sequence") or "").strip())
                    except ValueError:
                        continue
                    shape_batch.append((shape_id, pt_lat, pt_lon, pt_seq))
                    if len(shape_batch) >= BATCH_SIZE:
                        counts["shapes"] += _flush_batch(conn, shape_sql, shape_batch)
            counts["shapes"] += _flush_batch(conn, shape_sql, shape_batch)

        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON;")
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_violations:
            raise RuntimeError(f"Foreign key violations detected in trimmed DB: {fk_violations[:5]}")

        conn.execute("PRAGMA journal_mode = DELETE;")
        conn.execute("PRAGMA synchronous = FULL;")
        conn.close()
        conn = None  # type: ignore[assignment]

        os.replace(tmp_db, target_db)
    except Exception:
        if conn is not None:
            conn.close()
        if tmp_db.exists():
            tmp_db.unlink()
        raise

    return counts


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Trim an Israeli MoT GTFS directory or zip archive into a local SQLite corridor DB."
    )
    parser.add_argument("source", type=Path, help="Path to extracted GTFS directory or .zip archive.")
    parser.add_argument(
        "--output",
        "--db-path",
        dest="output",
        type=Path,
        default=None,
        help="Output SQLite DB path (defaults to configured DB_PATH).",
    )
    parser.add_argument("--min-lat", type=float, default=DEFAULT_MIN_LAT)
    parser.add_argument("--max-lat", type=float, default=DEFAULT_MAX_LAT)
    parser.add_argument("--min-lon", type=float, default=DEFAULT_MIN_LON)
    parser.add_argument("--max-lon", type=float, default=DEFAULT_MAX_LON)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    target_db = resolve_db_path(args.output or settings.resolved_db_path)
    counts = trim_gtfs_to_sqlite(
        args.source,
        target_db,
        min_lat=args.min_lat,
        max_lat=args.max_lat,
        min_lon=args.min_lon,
        max_lon=args.max_lon,
    )
    print(f"Trimmed GTFS database written to: {target_db}")
    for table, count in counts.items():
        print(f"  {table:<12} {count:>6}")


if __name__ == "__main__":
    main()
