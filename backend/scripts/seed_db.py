"""Deterministic bilingual seed dataset loader for Holon / Rishon LeZion / Tel Aviv."""

import argparse
from pathlib import Path
import sys
from typing import Any

# Allow running both as `python -m scripts.seed_db` and `python scripts/seed_db.py`.
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import db_session, format_seconds_to_gtfs_time, init_db, parse_gtfs_time_to_seconds

STOPS: tuple[tuple[str, str, str, str, float, float], ...] = (
    ("S_RISHON_CBS", "20101", "תחנה מרכזית ראשון לציון", "Rishon LeZion CBS", 31.9643, 34.7779),
    ("S_RISHON_ROTHSCHILD", "20102", "רוטשילד / הרצל ראשון לציון", "Rothschild / Herzl Rishon", 31.9698, 34.8012),
    ("S_HOLON_MALL", "20201", "קניון חולון", "Holon Mall", 32.0112, 34.7795),
    ("S_HOLON_HIT", "20206", "מכון טכנולוגי חולון (HIT) / גולומב", "Holon Institute of Technology (HIT) / Golomb", 32.0148, 34.7734),
    ("S_HOLON_SOKOLOV", "20202", "סוקולוב / חומה ומגדל חולון", "Sokolov / Homa U'Migdal Holon", 32.0175, 34.7772),
    # ~190m Haversine from S_HOLON_SOKOLOV for <400m walking 1-transfer tests.
    ("S_HOLON_SOKOLOV_NEAR", "20203", "שנקר / סוקולוב חולון", "Shenkar / Sokolov Holon", 32.0190, 34.7782),
    ("S_HOLON_JUNCTION", "20204", "צומת חולון", "Holon Junction", 32.0378, 34.7824),
    ("S_WOLFSON", "20205", "תחנת רכבת וולפסון", "Wolfson Station", 32.0355, 34.7600),
    ("S_TLV_CBS", "20301", "תחנה מרכזית תל אביב", "Tel Aviv Central Station", 32.0559, 34.7797),
    ("S_TLV_ALLENBY", "20302", "אלנבי / רוטשילד תל אביב", "Allenby / Rothschild TLV", 32.0642, 34.7717),
    ("S_TLV_CARMELIT", "20303", "מסוף כרמלית תל אביב", "Carmelit Terminal TLV", 32.0677, 34.7662),
    ("S_TLV_AZRIELI", "20304", "מרכז עזריאלי / השלום", "Azrieli Center / HaShalom", 32.0741, 34.7920),
    ("S_TLV_SAVIDOR", "20305", "תל אביב סבידור מרכז", "Tel Aviv Savidor Center", 32.0836, 34.7980),
    ("S_TLV_DIZENGOFF", "20306", "דיזנגוף סנטר תל אביב", "Dizengoff Center TLV", 32.0752, 34.7749),
    ("S_BAT_YAM_MALL", "20401", "קניון בת ים", "Bat Yam Mall", 32.0169, 34.7501),
)

ROUTES: tuple[tuple[str, str, str, str, str, int, str], ...] = (
    ("R189", "DAN", "189", "קניון חולון - תל אביב כרמלית", "Holon Mall - TLV Carmelit", 3, "2563EB"),
    ("R1", "DAN", "1", "קניון בת ים - תל אביב סבידור", "Bat Yam Mall - TLV Savidor", 3, "16A34A"),
    ("R173", "EGGED", "173", "ראשון לציון - מרכז עזריאלי", "Rishon LeZion - Azrieli Center", 3, "EA580C"),
    ("R74", "DAN", "74", "שנקר חולון - דיזנגוף סנטר", "Shenkar Holon - Dizengoff Center", 3, "7C3AED"),
    ("R204", "EGGED", "204", "ראשון לציון מרכזית - וולפסון", "Rishon CBS - Wolfson", 3, "0891B2"),
    ("R489", "NIGHT", "489", "קו לילה חולון - דיזנגוף סנטר", "Night Line Holon - Dizengoff", 3, "DC2626"),
)

CALENDARS: tuple[tuple[str, int, int, int, int, int, int, int, str, str], ...] = (
    ("SVC_WEEKDAY", 1, 1, 1, 1, 1, 0, 0, "20250101", "20281231"),
    ("SVC_FRIDAY", 0, 0, 0, 0, 0, 1, 0, "20250101", "20281231"),
    ("SVC_SATURDAY", 0, 0, 0, 0, 0, 0, 1, "20250101", "20281231"),
    ("SVC_DAILY", 1, 1, 1, 1, 1, 1, 1, "20250101", "20281231"),
)

STOP_COORDS: dict[str, tuple[float, float]] = {
    stop[0]: (stop[4], stop[5]) for stop in STOPS
}

# Route stop sequences with cumulative travel offsets (in minutes) from trip origin.
PATTERNS: list[dict[str, Any]] = [
    {
        "key": "189_0",
        "route_id": "R189",
        "direction_id": 0,
        "headsign": "תל אביב - כרמלית",
        "headsign_en": "Tel Aviv - Carmelit",
        "shape_id": "SHP_189_0",
        "stops": [
            ("S_HOLON_MALL", 0),
            ("S_HOLON_HIT", 2),
            ("S_HOLON_SOKOLOV", 5),
            ("S_HOLON_JUNCTION", 11),
            ("S_TLV_CBS", 18),
            ("S_TLV_ALLENBY", 24),
            ("S_TLV_CARMELIT", 28),
        ],
    },
    {
        "key": "189_1",
        "route_id": "R189",
        "direction_id": 1,
        "headsign": "קניון חולון",
        "headsign_en": "Holon Mall",
        "shape_id": "SHP_189_1",
        "stops": [
            ("S_TLV_CARMELIT", 0),
            ("S_TLV_ALLENBY", 4),
            ("S_TLV_CBS", 10),
            ("S_HOLON_JUNCTION", 17),
            ("S_HOLON_SOKOLOV", 23),
            ("S_HOLON_HIT", 26),
            ("S_HOLON_MALL", 28),
        ],
    },
    {
        "key": "1_0",
        "route_id": "R1",
        "direction_id": 0,
        "headsign": "תל אביב - סבידור מרכז",
        "headsign_en": "Tel Aviv - Savidor Center",
        "shape_id": "SHP_1_0",
        "stops": [
            ("S_BAT_YAM_MALL", 0),
            ("S_WOLFSON", 7),
            ("S_HOLON_JUNCTION", 13),
            ("S_TLV_CBS", 19),
            ("S_TLV_AZRIELI", 26),
            ("S_TLV_SAVIDOR", 31),
        ],
    },
    {
        "key": "173_0",
        "route_id": "R173",
        "direction_id": 0,
        "headsign": "מרכז עזריאלי / השלום",
        "headsign_en": "Azrieli Center / HaShalom",
        "shape_id": "SHP_173_0",
        "stops": [
            ("S_RISHON_ROTHSCHILD", 0),
            ("S_RISHON_CBS", 6),
            ("S_HOLON_MALL", 16),
            ("S_HOLON_SOKOLOV", 20),
            ("S_HOLON_JUNCTION", 26),
            ("S_TLV_AZRIELI", 36),
        ],
    },
    {
        "key": "74_0",
        "route_id": "R74",
        "direction_id": 0,
        "headsign": "דיזנגוף סנטר תל אביב",
        "headsign_en": "Dizengoff Center TLV",
        "shape_id": "SHP_74_0",
        "stops": [
            ("S_HOLON_HIT", 0),
            ("S_HOLON_SOKOLOV_NEAR", 3),
            ("S_WOLFSON", 9),
            ("S_TLV_ALLENBY", 17),
            ("S_TLV_DIZENGOFF", 23),
        ],
    },
    {
        "key": "204_0",
        "route_id": "R204",
        "direction_id": 0,
        "headsign": "וולפסון",
        "headsign_en": "Wolfson",
        # Deliberately omit shape_id to exercise stop-sequence polyline fallback.
        "shape_id": None,
        "stops": [
            ("S_RISHON_CBS", 0),
            ("S_BAT_YAM_MALL", 15),
            ("S_WOLFSON", 22),
        ],
    },
    {
        "key": "489_0",
        "route_id": "R489",
        "direction_id": 0,
        "headsign": "קו לילה - דיזנגוף סנטר",
        "headsign_en": "Night Line - Dizengoff Center",
        "shape_id": "SHP_489_0",
        "stops": [
            ("S_HOLON_MALL", 0),
            ("S_HOLON_HIT", 3),
            ("S_HOLON_JUNCTION", 9),
            ("S_TLV_CBS", 15),
            ("S_TLV_ALLENBY", 21),
            ("S_TLV_DIZENGOFF", 27),
        ],
    },
]


def _generate_departure_times(start_hour: int, end_hour: int, interval_min: int) -> list[str]:
    """Generate sorted HH:MM:SS departure times between start_hour and end_hour inclusive."""
    start_sec = start_hour * 3600
    end_sec = end_hour * 3600
    step_sec = interval_min * 60
    return [format_seconds_to_gtfs_time(sec) for sec in range(start_sec, end_sec + 1, step_sec)]


def _build_shapes() -> list[tuple[str, float, float, int]]:
    """Build smooth multi-point polyline shapes (with midpoints) for shaped patterns."""
    shape_rows: list[tuple[str, float, float, int]] = []
    for pattern in PATTERNS:
        shape_id = pattern["shape_id"]
        if not shape_id:
            continue

        coords = [STOP_COORDS[stop_id] for stop_id, _ in pattern["stops"]]
        seq = 1
        for idx, (lat, lon) in enumerate(coords):
            shape_rows.append((shape_id, lat, lon, seq))
            seq += 1
            if idx < len(coords) - 1:
                next_lat, next_lon = coords[idx + 1]
                # Midpoint with slight deterministic curve offset for cleaner map polylines.
                mid_lat = round((lat + next_lat) / 2.0 + 0.0007, 6)
                mid_lon = round((lon + next_lon) / 2.0 - 0.0005, 6)
                shape_rows.append((shape_id, mid_lat, mid_lon, seq))
                seq += 1
    return shape_rows


def _build_trips_and_stop_times() -> tuple[
    list[tuple[str, str, str, str, str, int, str | None]],
    list[tuple[str, int, int, str, str, str, int]],
]:
    """Generate deterministic weekday, Friday, Saturday, and after-midnight trips."""
    schedules: dict[tuple[str, str], list[str]] = {
        # Regular daytime schedules (Sun-Thu)
        ("189_0", "SVC_WEEKDAY"): _generate_departure_times(6, 23, 20),
        ("189_1", "SVC_WEEKDAY"): _generate_departure_times(6, 23, 20),
        ("1_0", "SVC_WEEKDAY"): _generate_departure_times(6, 22, 30),
        ("173_0", "SVC_WEEKDAY"): _generate_departure_times(6, 22, 30),
        ("74_0", "SVC_WEEKDAY"): _generate_departure_times(6, 22, 30),
        ("204_0", "SVC_WEEKDAY"): _generate_departure_times(7, 21, 60),
        # Shortened Israeli Friday schedules
        ("189_0", "SVC_FRIDAY"): _generate_departure_times(6, 15, 30),
        ("189_1", "SVC_FRIDAY"): _generate_departure_times(7, 15, 30),
        ("1_0", "SVC_FRIDAY"): _generate_departure_times(7, 14, 30),
        ("173_0", "SVC_FRIDAY"): _generate_departure_times(7, 14, 45),
        ("74_0", "SVC_FRIDAY"): _generate_departure_times(7, 14, 45),
        ("204_0", "SVC_FRIDAY"): _generate_departure_times(8, 14, 60),
        # Distinct Saturday / Shabbat sparse schedules
        ("189_0", "SVC_SATURDAY"): ["10:00:00", "12:00:00", "18:30:00", "20:00:00", "21:30:00", "23:00:00"],
        ("1_0", "SVC_SATURDAY"): ["10:30:00", "13:30:00", "19:00:00", "21:00:00"],
        # Late-night and after-midnight (>= 24:00:00) trips
        ("189_0", "SVC_DAILY"): ["24:10:00", "24:45:00"],
        ("489_0", "SVC_WEEKDAY"): ["23:30:00", "24:10:00", "24:45:00", "25:15:00", "25:45:00"],
        ("489_0", "SVC_FRIDAY"): ["23:45:00", "24:10:00", "24:45:00", "25:15:00", "25:45:00"],
        ("489_0", "SVC_SATURDAY"): ["23:30:00", "24:10:00", "24:45:00", "25:15:00"],
    }

    pattern_map = {pattern["key"]: pattern for pattern in PATTERNS}
    trips: list[tuple[str, str, str, str, str, int, str | None]] = []
    stop_times: list[tuple[str, int, int, str, str, str, int]] = []

    for (pattern_key, service_id), departures in schedules.items():
        pattern = pattern_map[pattern_key]
        svc_tag = service_id.removeprefix("SVC_")

        for idx, dep_time_str in enumerate(departures, start=1):
            base_seconds = parse_gtfs_time_to_seconds(dep_time_str)
            trip_id = f"T_{pattern_key}_{svc_tag}_{idx:02d}"
            trips.append(
                (
                    trip_id,
                    pattern["route_id"],
                    service_id,
                    pattern["headsign"],
                    pattern["headsign_en"],
                    pattern["direction_id"],
                    pattern["shape_id"],
                )
            )

            for seq, (stop_id, offset_min) in enumerate(pattern["stops"], start=1):
                arr_seconds = base_seconds + offset_min * 60
                # Slight dwell time at intermediate stops keeps schedules realistic.
                dep_seconds = arr_seconds + (20 if 1 < seq < len(pattern["stops"]) else 0)
                arr_str = format_seconds_to_gtfs_time(arr_seconds)
                dep_str = format_seconds_to_gtfs_time(dep_seconds)
                stop_times.append((trip_id, arr_seconds, dep_seconds, arr_str, dep_str, stop_id, seq))

    return trips, stop_times


def seed_database(db_path: Path | str | None = None) -> dict[str, int]:
    """Reset the SQLite schema and load the deterministic bilingual seed dataset."""
    resolved = init_db(db_path, reset=True)
    trips, stop_times = _build_trips_and_stop_times()
    shapes = _build_shapes()

    with db_session(resolved) as conn:
        conn.executemany(
            """
            INSERT INTO stops (stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            STOPS,
        )
        conn.executemany(
            """
            INSERT INTO routes (
                route_id, agency_id, route_short_name, route_long_name, route_long_name_en,
                route_type, route_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ROUTES,
        )
        conn.executemany(
            """
            INSERT INTO calendar (
                service_id, sunday, monday, tuesday, wednesday, thursday, friday, saturday,
                start_date, end_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            CALENDARS,
        )
        conn.executemany(
            """
            INSERT INTO trips (
                trip_id, route_id, service_id, trip_headsign, trip_headsign_en,
                direction_id, shape_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            trips,
        )
        conn.executemany(
            """
            INSERT INTO stop_times (
                trip_id, arrival_seconds, departure_seconds, arrival_time, departure_time,
                stop_id, stop_sequence
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            stop_times,
        )
        conn.executemany(
            """
            INSERT INTO shapes (shape_id, shape_pt_lat, shape_pt_lon, shape_pt_sequence)
            VALUES (?, ?, ?, ?)
            """,
            shapes,
        )

    return {
        "stops": len(STOPS),
        "routes": len(ROUTES),
        "calendar": len(CALENDARS),
        "trips": len(trips),
        "stop_times": len(stop_times),
        "shapes": len(shapes),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load Moovit Lite deterministic seed dataset into SQLite.")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="Optional SQLite output path (defaults to configured DB_PATH).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    target_path = init_db(args.db_path)
    counts = seed_database(target_path)
    print(f"Seeded Moovit Lite database at: {target_path}")
    for table, count in counts.items():
        print(f"  {table:<12} {count:>6}")


if __name__ == "__main__":
    main()
