"""Static SQLite schedule provider supporting Israeli calendars and after-midnight trips."""

from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from app.db import (
    SECONDS_PER_DAY,
    compute_minutes_until,
    datetime_to_service_seconds,
    db_session,
    get_active_service_ids,
    is_after_midnight_window,
)
from app.models import ArrivalItem, ArrivalsResult
from app.providers.base import StopNotFoundError
from app.services.mappers import DEFAULT_ROUTE_COLOR, get_stop_by_id, require_db_path


def _query_service_arrivals(
    conn: sqlite3.Connection,
    *,
    stop_id: str,
    service_ids: list[str],
    min_departure_seconds: int,
    limit: int,
) -> list[sqlite3.Row]:
    if not service_ids:
        return []

    placeholders = ", ".join("?" for _ in service_ids)
    # Parameterized IN clause keeps queries safe against injection.
    return conn.execute(
        f"""
        SELECT st.trip_id, st.arrival_time, st.departure_seconds,
               t.route_id, t.trip_headsign, t.trip_headsign_en,
               r.route_short_name, r.route_color
        FROM stop_times st
        JOIN trips t ON t.trip_id = st.trip_id
        JOIN routes r ON r.route_id = t.route_id
        WHERE st.stop_id = ?
          AND st.departure_seconds >= ?
          AND t.service_id IN ({placeholders})
        ORDER BY st.departure_seconds ASC
        LIMIT ?
        """,
        (stop_id, min_departure_seconds, *service_ids, limit),
    ).fetchall()


def _rows_to_candidates(
    rows: list[sqlite3.Row],
    *,
    current_seconds: int,
    from_previous_day: bool,
) -> list[tuple[int, str, str, ArrivalItem]]:
    out: list[tuple[int, str, str, ArrivalItem]] = []
    for row in rows:
        dep_sec = int(row["departure_seconds"])
        effective_sec = dep_sec - SECONDS_PER_DAY if from_previous_day else dep_sec
        item = ArrivalItem(
            route_id=str(row["route_id"]),
            route_short_name=str(row["route_short_name"]),
            route_color=str(row["route_color"] or DEFAULT_ROUTE_COLOR),
            trip_id=str(row["trip_id"]),
            trip_headsign=row["trip_headsign"],
            trip_headsign_en=row["trip_headsign_en"],
            arrival_time=str(row["arrival_time"]),
            minutes_until=compute_minutes_until(
                dep_sec,
                current_seconds,
                from_previous_day=from_previous_day,
            ),
            is_realtime=False,
        )
        out.append((effective_sec, item.route_short_name, item.trip_id, item))
    return out


class StaticSQLiteProvider:
    """TransitDataProvider backed by the local indexed SQLite GTFS database."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._db_path = db_path

    async def get_stop_arrivals(
        self,
        stop_id: str,
        now_dt: datetime,
        limit: int = 10,
    ) -> ArrivalsResult:
        """Return upcoming scheduled arrivals for stop_id as of now_dt."""
        resolved = require_db_path(self._db_path)
        current_seconds = datetime_to_service_seconds(now_dt)

        with db_session(resolved) as conn:
            stop = get_stop_by_id(conn, stop_id)
            if stop is None:
                raise StopNotFoundError(f"Stop not found: {stop_id}")

            candidates: list[tuple[int, str, str, ArrivalItem]] = []

            # Between 00:00 and 03:59, include previous service day trips encoded as >= 86400s.
            if is_after_midnight_window(now_dt):
                prev_services = get_active_service_ids(conn, now_dt.date() - timedelta(days=1))
                prev_rows = _query_service_arrivals(
                    conn,
                    stop_id=stop_id,
                    service_ids=prev_services,
                    min_departure_seconds=current_seconds + SECONDS_PER_DAY,
                    limit=limit,
                )
                candidates.extend(
                    _rows_to_candidates(
                        prev_rows, current_seconds=current_seconds, from_previous_day=True
                    )
                )

            today_services = get_active_service_ids(conn, now_dt.date())
            today_rows = _query_service_arrivals(
                conn,
                stop_id=stop_id,
                service_ids=today_services,
                min_departure_seconds=current_seconds,
                limit=limit,
            )
            candidates.extend(
                _rows_to_candidates(
                    today_rows, current_seconds=current_seconds, from_previous_day=False
                )
            )

        candidates.sort(key=lambda entry: (entry[0], entry[1], entry[2]))
        return ArrivalsResult(
            stop=stop,
            data_source="static",
            requested_mode="static",
            fallback_reason=None,
            arrivals=[entry[3] for entry in candidates[:limit]],
        )
