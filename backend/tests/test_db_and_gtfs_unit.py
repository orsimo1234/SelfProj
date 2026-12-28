"""Unit tests for SQLite schema, GTFS time helpers, calendars, seed_db, and trim_gtfs."""

from datetime import date, datetime
import math
from pathlib import Path
import sqlite3
import zipfile

import pytest

from app.db import (
    compute_minutes_until,
    datetime_to_service_seconds,
    db_session,
    format_seconds_to_gtfs_time,
    get_active_service_ids,
    init_db,
    is_after_midnight_window,
    parse_gtfs_time_to_seconds,
)
from scripts.seed_db import seed_database
from scripts.trim_gtfs import trim_gtfs_to_sqlite


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * earth_radius * math.asin(math.sqrt(a))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("00:00:00", 0),
        ("08:30:00", 30_600),
        ("8:05:09", 29_109),
        ("24:00:00", 86_400),
        ("24:30:00", 88_200),
        ("25:15:00", 90_900),
        (" 25:45:00 ", 92_700),
    ],
)
def test_parse_gtfs_time_to_seconds_valid(raw: str, expected: int) -> None:
    assert parse_gtfs_time_to_seconds(raw) == expected


@pytest.mark.parametrize(
    "bad_input",
    ["", "25:60:00", "12:00:60", "-1:00:00", "12:30", "ab:cd:ef", None],
)
def test_parse_gtfs_time_to_seconds_invalid(bad_input: object) -> None:
    with pytest.raises(ValueError):
        parse_gtfs_time_to_seconds(bad_input)  # type: ignore[arg-type]


def test_format_seconds_to_gtfs_time_and_validation() -> None:
    assert format_seconds_to_gtfs_time(0) == "00:00:00"
    assert format_seconds_to_gtfs_time(88_200) == "24:30:00"
    assert format_seconds_to_gtfs_time(90_900) == "25:15:00"

    for invalid in (-1, True, False, 12.5, "60"):
        with pytest.raises(ValueError):
            format_seconds_to_gtfs_time(invalid)  # type: ignore[arg-type]


def test_after_midnight_helpers() -> None:
    assert is_after_midnight_window(datetime(2026, 12, 24, 0, 0, 0)) is True
    assert is_after_midnight_window(datetime(2026, 12, 24, 3, 59, 59)) is True
    assert is_after_midnight_window(datetime(2026, 12, 24, 4, 0, 0)) is False
    assert is_after_midnight_window(datetime(2026, 12, 24, 23, 59, 59)) is False

    assert datetime_to_service_seconds(datetime(2026, 12, 24, 0, 15, 0)) == 900
    assert compute_minutes_until(88_200, 900, from_previous_day=True) == 15
    assert compute_minutes_until(30_900, 30_600, from_previous_day=False) == 5


def test_init_db_schema_indexes_and_foreign_keys(tmp_path: Path) -> None:
    db_file = tmp_path / "schema.db"
    init_db(db_file)

    expected_tables = {"stops", "routes", "calendar", "trips", "stop_times", "shapes"}
    expected_indexes = {
        "idx_stops_lat_lon",
        "idx_stops_code",
        "idx_routes_short_name",
        "idx_trips_route",
        "idx_trips_service",
        "idx_stop_times_stop_dep",
    }

    with db_session(db_file) as conn:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        indexes = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == expected_tables
        assert expected_indexes.issubset(indexes)
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO trips (trip_id, route_id, service_id) VALUES (?, ?, ?)",
                ("T_BAD", "NO_ROUTE", "NO_SVC"),
            )

        conn.execute(
            "INSERT INTO stops (stop_id, stop_code, stop_name, stop_lat, stop_lon) VALUES (?, ?, ?, ?, ?)",
            ("S1", "1001", "Test", 32.02, 34.78),
        )

    init_db(db_file, reset=True)
    with db_session(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM stops").fetchone()[0] == 0


def test_get_active_service_ids_israeli_week(tmp_path: Path) -> None:
    db_file = tmp_path / "calendar.db"
    init_db(db_file)

    with db_session(db_file) as conn:
        conn.executemany(
            """
            INSERT INTO calendar (
                service_id, sunday, monday, tuesday, wednesday, thursday, friday, saturday,
                start_date, end_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("WKDAY", 1, 1, 1, 1, 1, 0, 0, "20261201", "20261231"),
                ("FRI", 0, 0, 0, 0, 0, 1, 0, "20261201", "20261231"),
                ("SAT", 0, 0, 0, 0, 0, 0, 1, "20261201", "20261231"),
                ("ALL", 1, 1, 1, 1, 1, 1, 1, "20261201", "20261231"),
            ],
        )

        assert get_active_service_ids(conn, date(2026, 12, 20)) == ["ALL", "WKDAY"]  # Sun
        assert get_active_service_ids(conn, date(2026, 12, 24)) == ["ALL", "WKDAY"]  # Thu
        assert get_active_service_ids(conn, date(2026, 12, 25)) == ["ALL", "FRI"]    # Fri
        assert get_active_service_ids(conn, date(2026, 12, 26)) == ["ALL", "SAT"]    # Sat
        assert get_active_service_ids(conn, date(2026, 11, 30)) == []
        assert get_active_service_ids(conn, date(2027, 1, 1)) == []


def test_seed_database_deterministic_and_bilingual(tmp_path: Path) -> None:
    db_file = tmp_path / "seed.db"
    counts = seed_database(db_file)
    assert counts["stops"] == 15
    assert counts["routes"] == 6
    assert counts["calendar"] == 4
    assert counts["trips"] > 200
    assert counts["stop_times"] > 1000
    assert counts["shapes"] > 0

    with db_session(db_file) as conn:
        assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM stops WHERE stop_name IS NULL OR stop_name_en IS NULL"
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM routes WHERE route_long_name IS NULL OR route_long_name_en IS NULL"
            ).fetchone()[0]
            == 0
        )

        after_midnight = {
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT departure_time FROM stop_times WHERE departure_seconds >= 86400"
            ).fetchall()
        }
        assert {"24:10:00", "24:45:00", "25:15:00", "25:45:00"}.issubset(after_midnight)

        s1 = conn.execute(
            "SELECT stop_lat, stop_lon FROM stops WHERE stop_id = 'S_HOLON_SOKOLOV'"
        ).fetchone()
        s2 = conn.execute(
            "SELECT stop_lat, stop_lon FROM stops WHERE stop_id = 'S_HOLON_SOKOLOV_NEAR'"
        ).fetchone()
        assert _haversine_meters(s1["stop_lat"], s1["stop_lon"], s2["stop_lat"], s2["stop_lon"]) < 400.0

        r204_shaped = conn.execute(
            "SELECT COUNT(*) FROM trips WHERE route_id = 'R204' AND shape_id IS NOT NULL"
        ).fetchone()[0]
        assert r204_shaped == 0


def test_trim_gtfs_directory_and_nested_zip_with_bom(tmp_path: Path) -> None:
    gtfs_dir = tmp_path / "gtfs_src"
    gtfs_dir.mkdir()

    files = {
        "stops.txt": (
            "stop_id,stop_code,stop_name,stop_lat,stop_lon\n"
            "ST_IN_1,1001,חולון א,32.0112,34.7795\n"
            "ST_IN_2,1002,תל אביב ב,32.0559,34.7797\n"
            "ST_OUT,9999,חיפה,32.8000,34.9900\n"
        ),
        "routes.txt": (
            "route_id,agency_id,route_short_name,route_long_name,route_type,route_color\n"
            "RT_KEEP,DAN,189,חולון - תל אביב,3,#2563EB\n"
            "RT_ONE_STOP,DAN,999,חיפה - חולון,3,FF0000\n"
            "RT_UNUSED,EGGED,500,ירושלים,3,00FF00\n"
        ),
        "calendar.txt": (
            "service_id,sunday,monday,tuesday,wednesday,thursday,friday,saturday,start_date,end_date\n"
            "SVC_UNUSED,1,1,1,1,1,0,0,20260101,20261231\n"
        ),
        "calendar_dates.txt": (
            "service_id,date,exception_type\n"
            "SVC_CD_ONLY,20261224,1\n"
            "SVC_CD_ONLY,20261225,1\n"
            "SVC_CD_ONLY,20261226,2\n"
        ),
        "trips.txt": (
            "trip_id,route_id,service_id,trip_headsign,direction_id,shape_id\n"
            "TR_KEEP,RT_KEEP,SVC_CD_ONLY,תל אביב,0,SHP_KEEP\n"
            "TR_ONE_STOP,RT_ONE_STOP,SVC_CD_ONLY,חיפה,0,SHP_DROP\n"
            "TR_OUT,RT_UNUSED,SVC_UNUSED,ירושלים,0,SHP_DROP\n"
        ),
        "stop_times.txt": (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "TR_KEEP,24:30:00,24:30:00,ST_IN_1,1\n"
            "TR_KEEP,24:45:00,,ST_IN_2,2\n"
            "TR_ONE_STOP,09:00:00,09:00:00,ST_IN_1,1\n"
            "TR_ONE_STOP,10:30:00,10:30:00,ST_OUT,2\n"
            "TR_OUT,12:00:00,12:00:00,ST_OUT,1\n"
        ),
        "shapes.txt": (
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
            "SHP_KEEP,32.0112,34.7795,1\n"
            "SHP_KEEP,32.0559,34.7797,2\n"
            "SHP_DROP,32.8000,34.9900,1\n"
        ),
    }

    for name, content in files.items():
        (gtfs_dir / name).write_text(content, encoding="utf-8-sig")

    zip_path = tmp_path / "mock_mot.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(gtfs_dir / name, arcname=f"nested_gtfs/{name}")

    expected_counts = {
        "stops": 2,
        "routes": 1,
        "calendar": 1,
        "trips": 1,
        "stop_times": 2,
        "shapes": 2,
    }

    dir_db = tmp_path / "dir.db"
    zip_db = tmp_path / "zip.db"
    assert trim_gtfs_to_sqlite(gtfs_dir, dir_db) == expected_counts
    assert trim_gtfs_to_sqlite(zip_path, zip_db) == expected_counts

    for target_db in (dir_db, zip_db):
        with db_session(target_db) as conn:
            assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []
            st_rows = conn.execute(
                "SELECT arrival_seconds, departure_seconds FROM stop_times ORDER BY stop_sequence"
            ).fetchall()
            assert st_rows[0]["arrival_seconds"] == 88_200
            assert st_rows[1]["departure_seconds"] == 89_100
            cal_row = conn.execute(
                "SELECT thursday, friday, saturday, start_date, end_date FROM calendar WHERE service_id = 'SVC_CD_ONLY'"
            ).fetchone()
            assert (
                cal_row["thursday"],
                cal_row["friday"],
                cal_row["saturday"],
                cal_row["start_date"],
                cal_row["end_date"],
            ) == (1, 1, 0, "20261224", "20261225")


def test_trim_gtfs_error_validation(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        trim_gtfs_to_sqlite(tmp_path / "missing.zip", tmp_path / "out.db")

    empty_dir = tmp_path / "empty_dir"
    empty_dir.mkdir()
    with pytest.raises(ValueError):
        trim_gtfs_to_sqlite(empty_dir, tmp_path / "out.db", min_lat=32.1, max_lat=32.0)


def test_settings_default_lang_by_environment() -> None:
    from app.config import Settings

    assert Settings(app_env="development", _env_file=None).default_lang == "he"
    assert Settings(app_env="production", _env_file=None).default_lang == "en"
    assert Settings(app_env="production", default_lang="he", _env_file=None).default_lang == "he"
    assert Settings(app_env="development", default_lang="en", _env_file=None).default_lang == "en"
