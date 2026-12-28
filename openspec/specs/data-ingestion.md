# Spec: Data Ingestion & SQLite Schema (`data-ingestion`)

## 1. Intent
Provide a single, fast, local SQLite database (`backend/data/moovit_lite.db`) supporting viewport-indexed spatial stop lookups, scheduled arrivals (including after-midnight trips and weekday/weekend calendars), route polylines, and local A-to-B routing—populated either by a compact seed dataset (`seed_db.py`) or by trimming official Israeli Ministry of Transport GTFS feeds (`trim_gtfs.py`).

---

## 2. SQLite Schema & Indexes

```sql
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
    start_date TEXT NOT NULL,  -- YYYYMMDD
    end_date TEXT NOT NULL     -- YYYYMMDD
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
    arrival_seconds INTEGER NOT NULL,    -- Seconds since service day 00:00:00 (supports >= 86400 for after-midnight)
    departure_seconds INTEGER NOT NULL,  -- Seconds since service day 00:00:00
    arrival_time TEXT NOT NULL,          -- Original GTFS HH:MM:SS (e.g. "25:15:00")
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
```

---

## 3. Time & Calendar Normalization Rules (Checkable)

1. **GTFS Time Parsing (`parse_gtfs_time_to_seconds`):**
   - Must accept `HH:MM:SS` including `HH >= 24` (e.g., `"24:30:00"` -> `88200`, `"25:15:00"` -> `90900`).
   - Reject malformed strings or negative hours/minutes/seconds >= 60 with `ValueError`.
2. **After-Midnight Service Window:**
   - When querying arrivals for local wall-clock time between `00:00` and `03:59`, the backend MUST query **both**:
     - Today's active `service_id`s for `departure_seconds >= current_seconds`
     - Yesterday's active `service_id`s for `departure_seconds >= (current_seconds + 86400)` (normalized back by subtracting `86400` when computing `minutes_until`).
3. **Israeli Transit Week (`calendar`):**
   - Standard Israeli weekday service runs Sunday–Thursday; Friday is shortened; Saturday is weekend/Shabbat (sparse or night/special lines).
   - `calendar` queries must inspect `start_date <= YYYYMMDD <= end_date` AND the exact day-of-week column (`sunday`..`saturday` = 1).

---

## 4. Standalone GTFS Trimmer (`backend/scripts/trim_gtfs.py`)

- **Input:** Path to an extracted GTFS directory or `.zip` file (`israel-public-transportation.zip` from `data.gov.il`), plus bounding box arguments (defaulting to Holon / Rishon LeZion / Tel Aviv: `31.94, 32.12, 34.73, 34.86`).
- **Streaming & Memory Efficiency:** Stream CSV files (`stops.txt`, `stop_times.txt`, `trips.txt`, `routes.txt`, `calendar.txt`, `shapes.txt`) row-by-row rather than loading all nationwide `stop_times.txt` into memory.
- **Referential Integrity:**
  1. Keep only `stops` inside the bounding box.
  2. Keep `stop_times` referencing kept `stop_id`s; identify kept `trip_id`s.
  3. Keep `trips` in kept `trip_id`s (keeping only trips that have at least 2 stops inside the corridor so routes are traversable).
  4. Keep `routes`, `calendar`, and `shapes` referenced by kept `trips`.
  5. Optional `calendar_dates.txt` exceptions if present (handle gracefully if absent).
- **Output:** Atomically replace/rebuild `backend/data/moovit_lite.db` with all indexes created and assign deterministic high-contrast hex `route_color` values whenever a GTFS route omits `route_color`. Verified against real Israeli MoT GTFS (`israel-public-transportation.zip`: `3,353` stops, `2,038` routes, `5,960` calendars, `83,290` trips, `2,325,948` stop_times, `1,467,119` shapes; zero FK violations).

---

## 5. Seed Dataset (`backend/scripts/seed_db.py`)

- Must run standalone (`python -m scripts.seed_db`) with zero external downloads.
- Populates `15` deterministic bilingual (Hebrew + English) stops (including `S_HOLON_HIT` / `20206`), routes (including unshaped `R204` for stop-sequence fallback testing), shapes, weekday & weekend calendars, regular daytime trips, and after-midnight (`24:10:00`, `24:45:00`, `25:15:00`, `25:45:00`) trips across Holon, Rishon LeZion, and Tel Aviv so every feature and test runs immediately.
