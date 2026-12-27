"""Live arrival provider backed by the Open Bus Stride API (with strict timeout)."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.db import db_session, resolve_db_path
from app.models import ArrivalItem, ArrivalsResult, StopBase
from app.providers.base import LiveDataUnavailableError, ProviderError, StopNotFoundError
from app.services.transit_queries import DatabaseNotInitializedError


def _parse_arrival_datetime(raw_value: Any, reference_dt: datetime) -> datetime | None:
    """Parse an ISO timestamp or HH:MM(:SS) string returned by Stride into a datetime."""
    if not isinstance(raw_value, str):
        return None
    cleaned = raw_value.strip()
    if not cleaned:
        return None

    normalized = f"{cleaned[:-1]}+00:00" if cleaned.endswith("Z") else cleaned
    try:
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is not None and reference_dt.tzinfo is None:
            return parsed.astimezone(timezone.utc).replace(tzinfo=None)
        if parsed.tzinfo is None and reference_dt.tzinfo is not None:
            return parsed.replace(tzinfo=reference_dt.tzinfo)
        return parsed
    except ValueError:
        pass

    parts = cleaned.split(":")
    if len(parts) in (2, 3):
        try:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = int(parts[2]) if len(parts) == 3 else 0
            if 0 <= hours <= 23 and 0 <= minutes <= 59 and 0 <= seconds <= 59:
                return reference_dt.replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
        except ValueError:
            return None
    return None


def _extract_records(payload: Any) -> list[dict[str, Any]]:
    """Extract arrival record dicts from a list or paginated dict JSON payload."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("items", "arrivals"):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                return [item for item in candidate if isinstance(item, dict)]
    raise ProviderError("Malformed live API payload structure.", reason="live_parse_error")


def _first_present(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = record.get(key)
        if value is not None and str(value).strip() != "":
            return value
    return None


class LiveStrideProvider:
    """TransitDataProvider querying Open Bus Stride SIRI stop-monitoring endpoints."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
        db_path: Path | str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        raw_base = base_url if base_url is not None else settings.stride_api_base_url
        self._base_url = raw_base.rstrip("/")
        self._timeout_seconds = (
            settings.stride_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        self._db_path = db_path
        self._client = client

    async def get_stop_arrivals(
        self,
        stop_id: str,
        now_dt: datetime,
        limit: int = 10,
    ) -> ArrivalsResult:
        """Fetch live arrivals from Open Bus Stride and normalize them to domain schemas."""
        resolved = resolve_db_path(self._db_path)
        if not resolved.exists():
            raise DatabaseNotInitializedError(f"Database file not found: {resolved}")

        with db_session(resolved) as conn:
            stop_row = conn.execute(
                """
                SELECT stop_id, stop_code, stop_name, stop_name_en, stop_lat, stop_lon
                FROM stops
                WHERE stop_id = ?
                """,
                (stop_id,),
            ).fetchone()
            if stop_row is None:
                raise StopNotFoundError(f"Stop not found: {stop_id}")

            stop = StopBase(
                stop_id=str(stop_row["stop_id"]),
                stop_code=stop_row["stop_code"],
                stop_name=str(stop_row["stop_name"]),
                stop_name_en=stop_row["stop_name_en"],
                stop_lat=float(stop_row["stop_lat"]),
                stop_lon=float(stop_row["stop_lon"]),
            )

            route_rows = conn.execute(
                """
                SELECT route_id, route_short_name, route_color, route_long_name, route_long_name_en
                FROM routes
                """
            ).fetchall()

        if not stop.stop_code:
            raise LiveDataUnavailableError("Stop lacks GTFS stop_code for live lookup.")

        local_routes: dict[str, tuple[str, str, str | None, str | None]] = {
            str(r["route_short_name"]): (
                str(r["route_id"]),
                str(r["route_color"] or "2563EB"),
                r["route_long_name"],
                r["route_long_name_en"],
            )
            for r in route_rows
        }

        url = f"{self._base_url}/siri_ride_stops/list"
        params = {
            "siri_stop__code": stop.stop_code,
            "limit": limit * 2,
        }
        timeout = httpx.Timeout(self._timeout_seconds)

        if self._client is not None:
            response = await self._client.get(url, params=params, timeout=timeout)
        else:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url, params=params)

        response.raise_for_status()

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("Malformed JSON from live API.", reason="live_parse_error") from exc

        records = _extract_records(payload)
        arrivals: list[ArrivalItem] = []

        for idx, record in enumerate(records):
            short_name_raw = _first_present(
                record,
                "gtfs_route__route_short_name",
                "siri_route__line_ref",
                "route_short_name",
            )
            time_raw = _first_present(
                record,
                "gtfs_ride_stop__arrival_time",
                "expected_arrival_time",
                "arrival_time",
            )
            if short_name_raw is None or time_raw is None:
                continue

            arrival_dt = _parse_arrival_datetime(time_raw, now_dt)
            if arrival_dt is None:
                continue

            minutes_until = int((arrival_dt - now_dt).total_seconds() // 60)
            if minutes_until < -1:
                continue
            clamped_minutes = max(0, minutes_until)

            short_name = str(short_name_raw).strip()
            local_meta = local_routes.get(short_name)
            route_id = local_meta[0] if local_meta else f"LIVE_{short_name}"
            route_color = local_meta[1] if local_meta else "059669"

            headsign_raw = _first_present(
                record,
                "gtfs_route__route_long_name",
                "destination_name",
                "trip_headsign",
            )
            headsign = str(headsign_raw).strip() if headsign_raw is not None else (local_meta[2] if local_meta else None)
            headsign_en = local_meta[3] if local_meta else None

            trip_id_raw = _first_present(record, "siri_ride__id", "trip_id")
            trip_id = str(trip_id_raw) if trip_id_raw is not None else f"LIVE_{short_name}_{idx}"

            arrivals.append(
                ArrivalItem(
                    route_id=route_id,
                    route_short_name=short_name,
                    route_color=route_color,
                    trip_id=trip_id,
                    trip_headsign=headsign,
                    trip_headsign_en=headsign_en,
                    arrival_time=arrival_dt.strftime("%H:%M:%S"),
                    minutes_until=clamped_minutes,
                    is_realtime=True,
                )
            )

        arrivals.sort(key=lambda item: (item.minutes_until, item.route_short_name, item.trip_id))
        trimmed = arrivals[:limit]
        if not trimmed:
            raise LiveDataUnavailableError("No upcoming live arrivals returned.")

        return ArrivalsResult(
            stop=stop,
            data_source="live",
            requested_mode="live",
            fallback_reason=None,
            arrivals=trimmed,
        )
