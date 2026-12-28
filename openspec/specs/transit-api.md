# Spec: Transit API & Dual-Mode Strategy (`transit-api`)

## 1. Intent
Expose a clean, authoritative REST API in FastAPI that serves viewport-filtered stops, search results, route polylines, arrivals (Static SQLite or Live Open Bus Stride API with automatic fallback), and A-to-B trip plans—while keeping all secrets and external calls strictly on the backend.

---

## 2. Strategy Pattern (`TransitDataProvider`)

```python
class TransitDataProvider(Protocol):
    async def get_stop_arrivals(
        self,
        stop_id: str,
        now_dt: datetime,
        limit: int = 10,
    ) -> ArrivalsResult: ...
```

### Implementations
1. **`StaticSQLiteProvider` (Phase 1 Default):**
   - Queries `stops`, `stop_times`, `trips`, `routes`, and `calendar` in SQLite.
   - Returns `data_source = "static"`, `fallback_reason = None`.
2. **`LiveStrideProvider` (Phase 4):**
   - Queries Open Bus Stride API (configurable base URL & timeout via `.env`, default timeout `3.0s`) for the stop's `stop_code`.
   - Normalizes Stride arrival records into the same `ArrivalItem` schema (`route_short_name`, `headsign`, `arrival_time`, `minutes_until`, `is_realtime=True`).
   - Returns `data_source = "live"`, `fallback_reason = None`.
3. **`ProviderManager` (Coordinator):**
   - Accepts requested `mode: Literal["static", "live"]`.
   - If `mode == "static"`, delegates directly to `StaticSQLiteProvider`.
   - If `mode == "live"`, calls `LiveStrideProvider`. On `httpx.TimeoutException`, `httpx.HTTPError`, empty/malformed payload, or unexpected provider exception, catches the error, logs a warning, calls `StaticSQLiteProvider`, and returns `data_source = "fallback"` with a concise `fallback_reason` (e.g., `"live_api_timeout"`, `"live_api_error"`, `"no_live_data"`).

---

## 3. REST Endpoints & Request Cycle Mapping

All endpoints live under `/api`.

### 3.1 `GET /api/health`
- Verifies FastAPI is alive and SQLite connection succeeds.
- Response `200`: `{"status": "ok", "database": "connected", "stops_count": <int>}`.

### 3.2 `GET /api/config`
- Returns safe client runtime configuration from `.env`:
  ```json
  {
    "default_lang": "he",
    "default_data_mode": "static",
    "min_stop_zoom": 13,
    "max_viewport_stops": 150,
    "default_center": [32.025, 34.785],
    "default_zoom": 14
  }
  ```

### 3.3 `GET /api/stops`
- **Query Params:**
  - `min_lat: float`, `max_lat: float` (`-90..90`, `min_lat < max_lat`)
  - `min_lon: float`, `max_lon: float` (`-180..180`, `min_lon < max_lon`)
  - `zoom: int = 14` (`0..22`)
  - `limit: int = 150` (`1..150`)
- **Behavior:**
  - If `zoom < MIN_STOP_ZOOM` (13), returns `200` with `{"stops": [], "truncated": false, "zoom_too_low": true}` without dumping DB rows.
  - Otherwise queries `stops` using `BETWEEN ? AND ?` on `stop_lat` and `stop_lon` (`LIMIT limit + 1` to detect `truncated`).
- **Response `200`:**
  ```json
  {
    "stops": [
      {
        "stop_id": "1001",
        "stop_code": "20101",
        "stop_name": "קניון חולון",
        "stop_name_en": "Holon Mall",
        "stop_lat": 32.0112,
        "stop_lon": 34.7795
      }
    ],
    "count": 1,
    "truncated": false,
    "zoom_too_low": false
  }
  ```

### 3.4 `GET /api/search`
- **Query Params:** `q: str` (min length 1, max 80), `limit: int = 15` (max 30).
- **Behavior:** Searches `stops` (by `stop_name`, `stop_name_en`, `stop_code` with non-destructive Hebrew prefix-tolerant fallback) and `routes` (by `route_short_name`, `route_long_name`, `route_long_name_en`) using parameterized `LIKE`, plus `places` via curated bilingual corridor landmarks (`CORRIDOR_LANDMARKS`, e.g. HIT Holon) supplemented by OpenStreetMap **Photon** and **Nominatim** address fallback (`timeout=2.0s`, corridor bbox filter, `80m` dedupe, safe error fallback).
- **Response `200`:** `{"stops": [...], "routes": [...], "places": [...]}`.

### 3.5 `GET /api/stops/{stop_id}/arrivals`
- **Query Params:**
  - `mode: Literal["static", "live"] = "static"`
  - `at: Optional[str] = None` (ISO datetime override for deterministic testing; defaults to server `now`)
  - `limit: int = 10`
- **Errors:** `404` if `stop_id` does not exist in `stops`.
- **Response `200`:**
  ```json
  {
    "stop": { ... },
    "data_source": "static",
    "requested_mode": "static",
    "fallback_reason": null,
    "arrivals": [
      {
        "route_id": "R189",
        "route_short_name": "189",
        "route_color": "2563EB",
        "trip_id": "T189_1",
        "trip_headsign": "תל אביב - כרמלית",
        "trip_headsign_en": "Tel Aviv - Carmelit",
        "arrival_time": "08:42:00",
        "minutes_until": 5,
        "is_realtime": false
      }
    ]
  }
  ```

### 3.6 `GET /api/routes/{route_id}`
- **Errors:** `404` if `route_id` not found.
- **Response `200`:** Route metadata + ordered polyline coordinates `[[lat, lon], ...]` (from `shapes`, or fallback ordered `stops` of a representative trip) + ordered stop list for each direction.

### 3.7 `GET /api/plan`
- **Query Params:**
  - Either `origin_stop_id: str` OR (`origin_lat: float`, `origin_lon: float`, optional `origin_name: str`)
  - Either `destination_stop_id: str` OR (`destination_lat: float`, `destination_lon: float`, optional `destination_name: str`)
  - `departure_time: Optional[str] = None` (`HH:MM`, defaults to current server time)
  - `date: Optional[str] = None` (`YYYY-MM-DD`, defaults to today)
- **Errors:** `400` if origin/destination incomplete, `origin_stop_id == destination_stop_id`, or invalid time/date; `404` if a referenced stop ID does not exist.
- **Response `200`:** List of up to 5 ranked itineraries (0 or 1 transfer, comparing exact stops against nearby stops within `900m` + walking, with a guaranteed low-walk/direct comparison slot). Each `TransitLeg` includes road-accurate clipped GTFS `polyline` coordinates and ordered `stops` (`LegStop` with scheduled times). See `routing-engine.md`.
