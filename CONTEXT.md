# CONTEXT.md — Moovit Lite Session Memory & Running Log

> This file resides in the project root and maintains cross-session continuity (Course Module 5: Knowledge & Memory, Module 4: Audit Trail).
> A new entry is appended at the end of EVERY session before committing.

---

## Session 1 — 2026-12-17 (Project Framing, Core Docs & OpenSpec Initialization)

### Summary of Discussion & Decisions
- Analyzed both course presentations (`ASE27-1 lesson 2 for group 2.pptx` — Modules 4 & 6; `ASE27-1 lesson 1.pptx` — Modules 5 & 7) and aligned project engineering rules with:
  - **7-Part Agentic Workflow:** Intent → Specification → Context → Plan → Execution → Verification → Audit Trail.
  - **Module 6 Framing ("Written in Pencil"):** Problem Statement, Stakeholder List, Definition of Done, Out-of-Scope List, plus an explicit Assumptions List (`A1`–`A8`) in `openspec/project.md`.
  - **Module 7 Architecture & Trust Boundaries:** Untrusted React/Leaflet frontend, authoritative Python FastAPI backend (`.env` secrets, validation, external Open Bus Stride calls), local SQLite database with spatial & schedule indexes.
- Established **Moovit Lite** requirements:
  - Dual Data Mode via Strategy Pattern (`StaticSQLiteProvider` default + `LiveStrideProvider` with automatic graceful fallback and UI status badge).
  - Map viewport optimization (`min_lat`/`max_lat`/`min_lon`/`max_lon`, zoom threshold `13`, `300ms` debounce, `150` marker cap).
  - Full bilingual support (`he` RTL in local dev / `en` LTR in prod via `DEFAULT_LANG`).
  - Testing with `pytest` (backend) and `Vitest` (frontend).

### Files Created
- `AGENT.md`
- `PLAN.md` (14-day, 6-phase, 28-commit roadmap)
- `CONTEXT.md` (this file)
- `openspec/project.md`
- `openspec/specs/data-ingestion.md`
- `openspec/specs/transit-api.md`
- `openspec/specs/routing-engine.md`
- `openspec/specs/frontend-ui.md`
- `openspec/changes/001-mvp-foundation/proposal.md`
- `openspec/changes/001-mvp-foundation/design.md`
- `openspec/changes/001-mvp-foundation/tasks.md`

### Current Status & Completed `PLAN.md` Items
- Zero application code written (strictly adhering to Step 1 rules).
- Completed:
  - `[x]` Day 1 — Commit 1: Core documentation (`AGENT.md`, `PLAN.md`, `CONTEXT.md`) and `OpenSpec` structure.

### Next Steps (For Next Session)
1. Review and approve the OpenSpec framing, explicit assumptions (`A1`–`A8` in `openspec/project.md`), and 14-day `PLAN.md` roadmap.
2. Execute **Day 1 — Commit 2**: Initialize Git repository, create `.gitignore` and `.env.example` (`DEFAULT_LANG=he`), and scaffold the `backend/` (FastAPI) and `frontend/` (React + Vite + Tailwind) skeletons.

---

## Session 2 — 2026-12-17 (Day 1 — Commit 2: Git Initialization, Env Templates & Backend/Frontend Skeletons)

### Summary & Decisions
- Initialized Git repository on branch `main` and created **Day 1 — Commit 1** (`8c9966e`: `chore(docs): initialize AGENT.md, PLAN.md, CONTEXT.md, and OpenSpec structure`).
- Added root `.gitignore` excluding `.env*` (while preserving `!.env.example` and `!**/.env.example`), local SQLite `.db` files, raw GTFS `.zip` archives, Python `.venv/`/caches, and frontend `node_modules/`/`dist/` outputs.
- Created safe environment templates (`.env.example`, `backend/.env.example`, `frontend/.env.example`) defaulting to `DEFAULT_LANG=he` / `VITE_DEFAULT_LANG=he`, `DEFAULT_DATA_MODE=static`, and `DB_PATH=data/moovit_lite.db` with zero secrets.
- Scaffolded FastAPI `backend/` skeleton (`app/config.py` with Pydantic `BaseSettings`, `app/main.py` with CORS, `GET /api/health` returning `"not_initialized"` gracefully prior to Day 2 DB seeding, and `GET /api/config` exposing safe runtime defaults).
- Scaffolded React + Vite + Tailwind CSS v3 `frontend/` skeleton (`vite.config.js` with `/api` proxy, `tailwind.config.js`, `src/config.js`, RTL-safe `src/App.jsx` fetching `/api/health` and `/api/config` with `AbortController`).

### Files Created & Modified
- Created:
  - `.gitignore`
  - `.env.example`
  - `backend/.env.example`
  - `backend/requirements.txt`
  - `backend/data/.gitkeep`
  - `backend/app/__init__.py`
  - `backend/app/config.py`
  - `backend/app/main.py`
  - `frontend/.env.example`
  - `frontend/package.json`, `frontend/package-lock.json`
  - `frontend/vite.config.js`, `frontend/tailwind.config.js`, `frontend/postcss.config.js`
  - `frontend/index.html`
  - `frontend/src/index.css`, `frontend/src/config.js`, `frontend/src/main.jsx`, `frontend/src/App.jsx`
- Modified:
  - `PLAN.md` (checked off Day 1 — Commit 2)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off Day 1 skeleton task)
  - `CONTEXT.md` (this Session 2 log)

### Verification Results
- **Backend (`TestClient` + live Uvicorn):** `GET /api/health` returned `200` (`{"status": "ok", "database": "not_initialized", "stops_count": 0}`) with CORS header `access-control-allow-origin: http://localhost:5173`; `GET /api/config` returned `200` with `default_lang: "he"`, `default_data_mode: "static"`, `min_stop_zoom: 13`, `max_viewport_stops: 150`, `default_center: [32.025, 34.785]`, `default_zoom: 14`.
- **Frontend (`vite build` + Vite dev server):** `npm run build` succeeded cleanly (`dist/index.html` generated); Vite dev server responded HTTP `200` on `http://127.0.0.1:5173` serving `Moovit Lite`.
- **Git hygiene:** `git check-ignore` confirmed `.env`, `backend/.env`, `frontend/.env`, `backend/data/*.db`, `backend/data/*.zip`, `backend/.venv`, `frontend/node_modules`, and `frontend/dist` are ignored while `.env.example` files remain tracked.

### Completed `PLAN.md` Items
- `[x]` **Day 1 — Commit 2:** Initialize Git repository, `.gitignore`, `.env.example`, FastAPI `backend/` skeleton, and React + Vite + Tailwind `frontend/` skeleton.

### Next Steps (For Next Session)
1. Commit Day 1 — Commit 2 changes: `chore(setup): initialize git, env templates, and backend/frontend skeletons`.
2. Execute **Day 2 — Commit 3**: Implement `backend/app/db.py` with normalized SQLite schema (`stops`, `routes`, `calendar`, `trips`, `stop_times`, `shapes`), spatial/schedule indexes, and GTFS time helpers (`>= 24:00:00`).

---

## Session 3 — 2026-12-24 (Day 2 — Commit 3: SQLite Schema, Indexes & GTFS Time Helpers)

### Summary & Decisions
- Implemented `backend/app/db.py` matching `openspec/specs/data-ingestion.md` §2–§3:
  - Normalized SQLite schema (`stops`, `routes`, `calendar`, `trips`, `stop_times`, `shapes`) with all 6 performance indexes (`idx_stops_lat_lon`, `idx_stops_code`, `idx_routes_short_name`, `idx_trips_route`, `idx_trips_service`, `idx_stop_times_stop_dep`).
  - Connection helpers (`resolve_db_path`, `get_connection`, `db_session`, `init_db`) enabling `PRAGMA foreign_keys = ON` and explicitly closing connections in `finally` to avoid Windows file lock leaks.
  - Calendar lookup helper (`get_active_service_ids`) using a static weekday allowlist and parameterized `start_date`/`end_date` filtering for the Israeli transit week.
  - GTFS time helpers (`parse_gtfs_time_to_seconds`, `format_seconds_to_gtfs_time`, `is_after_midnight_window`, `datetime_to_service_seconds`, `compute_minutes_until`) supporting `>= 24:00:00` trips and strict input validation.
- Updated `backend/app/main.py` so `GET /api/health` uses `db_session(db_file)` while keeping the `if not db_file.exists()` guard (`database: "not_initialized"`).

### Files Created & Modified
- Created:
  - `backend/app/db.py`
- Modified:
  - `backend/app/main.py` (wired `GET /api/health` to `db_session`)
  - `PLAN.md` (checked off Day 2 — Commit 3)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off SQLite schema / `db.py` task)
  - `CONTEXT.md` (this Session 3 log)

### Verification Results
- Ran Python verification suite against a temporary SQLite database (no `.db` file left in `backend/data/`):
  - All 6 tables and 6 indexes created accurately; `PRAGMA foreign_keys = 1` enforced (`IntegrityError` raised on invalid FK); `init_db(..., reset=True)` cleanly cleared tables.
  - `get_active_service_ids` returned exact active services for Sunday, Thursday, Friday, Saturday, and out-of-range dates.
  - All GTFS time helpers verified (`08:30:00`, `8:05:09`, `24:00:00`, `24:30:00`, `25:15:00`, malformed inputs rejected, after-midnight window `00:00–03:59`, `compute_minutes_until` previous-day normalization).
  - FastAPI `TestClient` verified `/api/health` returns `"not_initialized"` when DB is absent and `"connected"` with `stops_count: 1` when pointed at the seeded temp DB.

### Completed `PLAN.md` Items
- `[x]` **Day 2 — Commit 3:** Implement `backend/app/db.py` with normalized SQLite schema, spatial/schedule indexes, and GTFS time helpers (`>= 24:00:00`).

### Next Steps (For Next Session)
1. Commit Day 2 — Commit 3 changes: `feat(db): create SQLite schema with spatial/schedule indexes and GTFS time helpers`.
2. Execute **Day 2 — Commit 4**: Implement deterministic `backend/scripts/seed_db.py` (bilingual Holon/Rishon LeZion/Tel Aviv dataset with after-midnight & weekend trips) and standalone `backend/scripts/trim_gtfs.py` for Israeli MoT GTFS (`data.gov.il`).

---

## Session 4 — 2026-12-24 (Day 2 — Commit 4: Seed Dataset Loader & Standalone GTFS Trimmer)

### Summary & Decisions
- Created `backend/scripts/__init__.py` and `backend/scripts/seed_db.py` providing a deterministic bilingual dataset for the Holon / Rishon LeZion / Tel Aviv corridor (runnable via `python -m scripts.seed_db` or `python scripts/seed_db.py`):
  - **14 bilingual stops** (including `S_HOLON_SOKOLOV` and `S_HOLON_SOKOLOV_NEAR` ~191.6m apart for `<400m` walking 1-transfer tests).
  - **6 bilingual routes** (`R189` both directions, `R1`, `R173`, `R74`, `R204` intentionally with `shape_id=None` for stop-sequence polyline fallback, and night line `R489`).
  - **4 calendars** (`SVC_WEEKDAY` Sun–Thu, `SVC_FRIDAY`, `SVC_SATURDAY`, `SVC_DAILY`, `20250101`–`20281231`).
  - **322 trips / 1,766 stop_times / 60 shape points**, including explicit after-midnight departures (`24:10:00`, `24:45:00`, `25:15:00`, `25:45:00`).
- Created standalone streaming `backend/scripts/trim_gtfs.py` matching `openspec/specs/data-ingestion.md` §4:
  - Streams GTFS CSV files row-by-row (`utf-8-sig` for Israeli MoT UTF-8 BOM) from either an extracted directory or a `.zip` archive (including single nested directory inside zip).
  - Enforces corridor bounding box (default `31.94–32.12`, `34.73–34.86`), filters trips with `< 2` corridor stops, preserves referential integrity across `routes`, `calendar` (plus graceful `calendar_dates.txt` `exception_type=1` synthesis), `trips`, `stop_times`, and optional `shapes`.
  - Builds into a temp SQLite file, verifies `PRAGMA foreign_key_check`, restores durable journal/sync pragmas, and swaps atomically via `os.replace`.
- Seeded local `backend/data/moovit_lite.db` (confirmed gitignored).

### Files Created & Modified
- Created:
  - `backend/scripts/__init__.py`
  - `backend/scripts/seed_db.py`
  - `backend/scripts/trim_gtfs.py`
- Modified:
  - `PLAN.md` (checked off Day 2 — Commit 4)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off `seed_db.py` and `trim_gtfs.py` task)
  - `CONTEXT.md` (this Session 4 log)

### Verification Results
- `python -m scripts.seed_db` populated `backend/data/moovit_lite.db` (`stops: 14`, `routes: 6`, `calendar: 4`, `trips: 322`, `stop_times: 1766`, `shapes: 60`).
- Seeded DB checks passed: zero FK violations, 100% bilingual names, Sun–Thu/Fri/Sat calendar filtering, after-midnight times (`24:10:00`, `24:45:00`, `25:15:00`, `25:45:00`), `WALK_TRANSFER_DISTANCE_M=191.6`, and `R204` `shape_id IS NULL`.
- `TestClient(app).get("/api/health")` returned `{"status": "ok", "database": "connected", "stops_count": 14}`.
- `trim_gtfs.py` verified against both extracted directory and nested `.zip` archive with UTF-8 BOM, 1-stop trip filtering, `24:30:00` time preservation, `calendar_dates.txt`-only service synthesis, zero FK violations, and CLI execution.
- `git check-ignore` confirmed `backend/data/moovit_lite.db` is ignored by `.gitignore`.

### Completed `PLAN.md` Items
- `[x]` **Day 2 — Commit 4:** Implement deterministic `seed_db.py` and standalone `trim_gtfs.py`.

### Next Steps (For Next Session)
1. Commit Day 2 — Commit 4 changes: `feat(gtfs): add seed dataset loader and standalone Israeli MoT GTFS trimmer`.
2. Start **Phase 2 — Day 3 — Commit 5**: Define Pydantic domain/response models (`backend/app/models/`) and `TransitDataProvider` Strategy interface + `ProviderManager` (`backend/app/providers/base.py`, `manager.py`).

---

## Session 5 — 2026-12-24 (Day 3 — Commit 5: Pydantic Schemas & TransitDataProvider Strategy Base)

### Summary & Decisions
- Started **Phase 2: Backend Development** with Day 3 — Commit 5:
  - Created `backend/app/models/transit.py` and `backend/app/models/__init__.py` defining all shared Pydantic v2 schemas matching `openspec/specs/transit-api.md` and `openspec/specs/routing-engine.md`: `HealthResponse`, `ClientConfigResponse`, `StopBase`, `ViewportQuery` (with strict coordinate, zoom, limit `<= 150`, and `min < max` validation), `ViewportStopsResponse`, `RouteSummary`, `SearchResponse`, `RouteDirectionDetail`, `RouteDetailResponse`, `ArrivalItem`, `ArrivalsResult` (`ArrivalsResponse` alias), `TransitLeg`, `WalkLeg`, discriminated union `ItineraryLeg`, `Itinerary`, and `PlanResponse`.
  - Created `backend/app/providers/base.py` defining `@runtime_checkable TransitDataProvider(Protocol)` and domain errors (`StopNotFoundError`, `ProviderError`, `LiveDataUnavailableError`).
  - Created `backend/app/providers/manager.py` implementing `ProviderManager` with runtime Static/Live switching, automatic graceful fallback to static provider on timeout (`live_api_timeout`), HTTP error (`live_api_error`), `ProviderError` (`exc.reason`), unconfigured live provider (`live_provider_not_configured`), empty arrivals (`no_live_data`), and unexpected errors — while propagating `StopNotFoundError` directly so 404s are never masked.
  - Updated `backend/app/main.py` to import `HealthResponse` and `ClientConfigResponse` from `app.models`, removing duplicate local model definitions.

### Files Created & Modified
- Created:
  - `backend/app/models/__init__.py`
  - `backend/app/models/transit.py`
  - `backend/app/providers/__init__.py`
  - `backend/app/providers/base.py`
  - `backend/app/providers/manager.py`
- Modified:
  - `backend/app/main.py` (reused shared schemas from `app.models`)
  - `PLAN.md` (checked off Day 3 — Commit 5)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off Pydantic schemas & Strategy base task)
  - `CONTEXT.md` (this Session 5 log)

### Verification Results
- `ViewportQuery` accepted valid bounds and rejected inverted bounds, equal bounds, `limit=151`, and `zoom=23`.
- All response models serialized cleanly; `PlanResponse` JSON round-trip preserved discriminated union types (`TransitLeg`, `WalkLeg`).
- `isinstance(..., TransitDataProvider)` returned `True` for conforming provider.
- `ProviderManager` verified across all 7 scenarios (`static`, healthy `live`, `httpx.ReadTimeout`, `httpx.ConnectError`, empty live arrivals, `live_provider=None`, and `StopNotFoundError` propagation) plus `LiveDataUnavailableError` and custom `ProviderError`.
- FastAPI `TestClient(app)` verified `GET /api/health` (`200`, `database: "connected"`, `stops_count: 14`) and `GET /api/config` (`200`, `default_lang: "he"`).

### Completed `PLAN.md` Items
- `[x]` **Day 3 — Commit 5:** Define Pydantic domain/response models (`backend/app/models/`) and `TransitDataProvider` Strategy interface + `ProviderManager`.

### Next Steps (For Next Session)
1. Commit Day 3 — Commit 5 changes: `feat(api): add Pydantic schemas and TransitDataProvider strategy interface`.
2. Execute **Day 3 — Commit 6**: Implement `GET /api/stops` (strict bounding box `min_lat`/`max_lat`/`min_lon`/`max_lon`, `zoom >= 13` guard, `limit <= 150` cap) and `GET /api/search` (stops & routes by name/code/number).

---

## Session 6 — 2026-12-24 (Day 3 — Commit 6: Viewport Stops & Transit Search Endpoints)

### Summary & Decisions
- Completed **Day 3** by implementing viewport-optimized stops loading and bilingual transit search matching `openspec/specs/transit-api.md` §3.3–§3.4:
  - Created `backend/app/services/transit_queries.py` and `backend/app/services/__init__.py`:
    - `DatabaseNotInitializedError` prevents read endpoints from silently creating an empty DB file (mapped to HTTP `503` in routers).
    - `get_stops_in_viewport` enforces `zoom >= min_stop_zoom` (returning `stops=[]`, `zoom_too_low=True` below threshold), runs an indexed `BETWEEN` range query against `idx_stops_lat_lon`, and queries `effective_limit + 1` rows to detect `truncated` cleanly without a separate `COUNT(*)` query.
    - `search_transit` escapes SQL `LIKE` wildcards (`\`, `%`, `_`) with `ESCAPE '\'` and searches bilingual stop/route names, stop codes, and route short names—ranking exact code/route matches first, prefix matches second, and substring matches third.
  - Created `backend/app/routers/stops.py` (`GET /api/stops` with `Annotated[ViewportQuery, Query()]`), `backend/app/routers/search.py` (`GET /api/search` with blank-query guard), and `backend/app/routers/__init__.py`.
  - Registered `stops_router` and `search_router` in `backend/app/main.py`.

### Files Created & Modified
- Created:
  - `backend/app/services/__init__.py`
  - `backend/app/services/transit_queries.py`
  - `backend/app/routers/__init__.py`
  - `backend/app/routers/stops.py`
  - `backend/app/routers/search.py`
- Modified:
  - `backend/app/main.py` (registered `stops_router` and `search_router`)
  - `PLAN.md` (checked off Day 3 — Commit 6)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off `/api/stops` and `/api/search` task)
  - `CONTEXT.md` (this Session 6 log)

### Verification Results
- `GET /api/stops`: verified full corridor (`count=14`, `truncated=False`), zoom guard (`zoom=12` -> `stops=[]`, `zoom_too_low=True`), truncation (`limit=5` -> `truncated=True`), tight Holon bbox (exact 3 Holon stops), and HTTP `422` on missing/inverted/out-of-range params.
- `EXPLAIN QUERY PLAN` confirmed `SEARCH stops USING INDEX idx_stops_lat_lon (stop_lat>? AND stop_lat<?)`.
- `GET /api/search`: verified Hebrew (`חולון`), case-insensitive English (`holon`), exact stop code (`20201` -> `S_HOLON_MALL` first), exact route ranking (`1` -> `R1` before `R173`/`R189`), wildcard escaping (`%` -> empty results), and HTTP `422` on blank/oversized queries or `limit=31`.
- Regression checks on `GET /api/health` (`connected`, `stops_count=14`) and `GET /api/config` (`200`) passed.

### Completed `PLAN.md` Items
- `[x]` **Day 3 — Commit 6:** Implement `GET /api/stops` (viewport bbox + zoom guard + marker cap) and `GET /api/search`.

### Next Steps (For Next Session)
1. Commit Day 3 — Commit 6 changes: `feat(api): implement viewport-filtered stops endpoint and transit search`.
2. Execute **Day 4 — Commit 7**: Implement `GET /api/routes/{route_id}` returning route metadata, ordered stops by direction, and polyline coordinates from `shapes` (with stop-sequence fallback).

---

## Session 7 — 2026-12-24 (Day 4 — Commit 7: Route Detail & Polyline Geometry Endpoint)

### Summary & Decisions
- Implemented `GET /api/routes/{route_id}` matching `openspec/specs/transit-api.md` §3.6:
  - Added `RouteNotFoundError` and `get_route_detail` in `backend/app/services/transit_queries.py` (exported in `backend/app/services/__init__.py`).
  - For each distinct `direction_id`, selects a deterministic representative trip favoring non-empty `shape_id`, then max stop count, then `trip_id ASC`.
  - Queries ordered stops from `stop_times JOIN stops`, loads polyline coordinates from `shapes` (`polyline_source="shape"`), and falls back cleanly to ordered stop coordinates (`polyline_source="stops"`) when no shape geometry exists (e.g., `R204`).
  - Created `backend/app/routers/routes.py` mapping `RouteNotFoundError` to HTTP `404` and `DatabaseNotInitializedError` to HTTP `503`.
  - Exported `routes_router` from `backend/app/routers/__init__.py` and registered it in `backend/app/main.py`.

### Files Created & Modified
- Created:
  - `backend/app/routers/routes.py`
- Modified:
  - `backend/app/services/transit_queries.py` (added `RouteNotFoundError`, `get_route_detail`)
  - `backend/app/services/__init__.py`
  - `backend/app/routers/__init__.py`
  - `backend/app/main.py` (registered `routes_router`)
  - `PLAN.md` (checked off Day 4 — Commit 7)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off `/api/routes/{route_id}` task)
  - `CONTEXT.md` (this Session 7 log)

### Verification Results
- `GET /api/routes/R189` -> `200`: 2 directions (`0`, `1`), both `polyline_source="shape"`, 6 ordered stops each, 11 polyline coordinates each, top-level `polyline == directions[0].polyline`.
- `GET /api/routes/R204` -> `200`: 1 direction, `polyline_source="stops"` fallback verified, 3 ordered stops matching exact polyline coordinates.
- `GET /api/routes/NO_SUCH_ROUTE` -> `404`.
- Regression checks on `/api/health`, `/api/stops`, and `/api/search` passed (`200`).

### Completed `PLAN.md` Items
- `[x]` **Day 4 — Commit 7:** Implement `GET /api/routes/{route_id}` returning route metadata, ordered stops by direction, and polyline coordinates from `shapes` (with stop-sequence fallback).

### Next Steps (For Next Session)
1. Commit Day 4 — Commit 7 changes: `feat(api): implement route detail and polyline geometry endpoint`.
2. Execute **Day 4 — Commit 8**: Implement `StaticSQLiteProvider` and `GET /api/stops/{stop_id}/arrivals` handling active weekday/weekend `calendar` rules and after-midnight (`00:00–03:59` querying previous day's `>= 24:00:00` trips).

---

## Session 8 — 2026-12-24 (Day 4 — Commit 8: StaticSQLiteProvider & Stop Arrivals Endpoint)

### Summary & Decisions
- Completed **Day 4** by implementing `StaticSQLiteProvider` and `GET /api/stops/{stop_id}/arrivals` matching `openspec/specs/transit-api.md` §2 & §3.5 and `openspec/specs/data-ingestion.md` §3:
  - Created `backend/app/providers/static_sqlite.py` (exported in `backend/app/providers/__init__.py`) conforming to `TransitDataProvider`.
  - Handles Israeli weekday/Friday/Saturday calendars via `get_active_service_ids`.
  - Between `00:00` and `03:59` (`is_after_midnight_window`), queries both previous service day trips (`departure_seconds >= current_seconds + 86400`) and current day trips, normalizing `minutes_until` accurately before sorting and slicing to `limit`.
  - Added `GET /api/stops/{stop_id}/arrivals` to `backend/app/routers/stops.py` using FastAPI dependency `get_provider_manager()`, supporting `mode` (`static`/`live`), optional ISO datetime override `at`, and `limit` (`1..50`). Maps `StopNotFoundError` to `404`, invalid `at` to `422`, and `DatabaseNotInitializedError` to `503`.

### Files Created & Modified
- Created:
  - `backend/app/providers/static_sqlite.py`
- Modified:
  - `backend/app/providers/__init__.py`
  - `backend/app/routers/stops.py`
  - `PLAN.md` (checked off Day 4 — Commit 8)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off `StaticSQLiteProvider` task)
  - `CONTEXT.md` (this Session 8 log)

### Verification Results
- `StaticSQLiteProvider` satisfies `isinstance(..., TransitDataProvider)`.
- Verified weekday daytime (`2026-12-24T08:00:00`), Friday afternoon (`2026-12-25T16:00:00` showing night lines only), Saturday morning (`2026-12-26T09:30:00` -> `189` at `10:00:00`, 30m), and after-midnight (`2026-12-25T00:15:00` -> `24:45:00` 30m, `25:15:00` 60m, `25:45:00` 90m before Friday `06:00:00` 345m).
- Verified `mode=live` degrades gracefully (`data_source="fallback"`, `requested_mode="live"`, `fallback_reason="live_provider_not_configured"`), unknown stops return `404` in both modes, and invalid `at` returns `422`.
- `EXPLAIN QUERY PLAN` confirmed `SEARCH st USING INDEX idx_stop_times_stop_dep (stop_id=? AND departure_seconds>?)`.

### Completed `PLAN.md` Items
- `[x]` **Day 4 — Commit 8:** Implement `StaticSQLiteProvider` and `GET /api/stops/{stop_id}/arrivals` with calendar and after-midnight support.

### Next Steps (For Next Session)
1. Execute **Day 5 — Commit 9**: Implement 0-transfer direct trip search service (`backend/app/services/routing.py`) and expose `GET /api/plan`.

---

## Session 9 — 2026-12-24 (Day 5 — Commit 9: 0-Transfer Direct Trip Planner & `/api/plan` Endpoint)

### Summary & Decisions
- Implemented 0-transfer (direct trip) A-to-B routing matching `openspec/specs/routing-engine.md` §2.1–§2.3 & §3 and `openspec/specs/transit-api.md` §3.7:
  - Created `backend/app/services/routing.py` (exported in `backend/app/services/__init__.py`):
    - Domain errors: `SameOriginDestinationError` and `InvalidRoutingTimeError`.
    - Strict parsers: `parse_departure_time` (`HH:MM` or `HH:MM:SS`, `00:00–23:59`) and `parse_service_date` (`YYYY-MM-DD`).
    - `find_direct_itineraries` performs a parameterized `stop_times` self-join filtered by active calendar `service_id`s and `st_dest.stop_sequence > st_orig.stop_sequence`, returning `(arr_sec, trip_id, Itinerary)` tuples ready to merge with Commit 10's 1-transfer candidates.
    - `plan_trip` validates stops, sorts deterministically by `(arrival_seconds, transfers, total_minutes, departure_time, trip_id)`, and returns top 5 itineraries.
  - Created `backend/app/routers/plan.py` (`GET /api/plan`, mapping same-origin/invalid time/date to `400`, unknown stops to `404`, and missing DB to `503`).
  - Exported `plan_router` in `backend/app/routers/__init__.py` and registered it in `backend/app/main.py`.

### Files Created & Modified
- Created:
  - `backend/app/services/routing.py`
  - `backend/app/routers/plan.py`
- Modified:
  - `backend/app/services/__init__.py`
  - `backend/app/routers/__init__.py`
  - `backend/app/main.py` (registered `plan_router`)
  - `PLAN.md` (checked off Day 5 — Commit 9)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off 0-transfer routing task)
  - `CONTEXT.md` (this Session 9 log)

### Verification Results
- `S_HOLON_MALL -> S_TLV_CARMELIT` (`08:15`, `2026-12-24`): `200`, 5 direct itineraries (`transfers=0`), first `08:20:00 -> 08:47:00` (`total_minutes=32`, line `189`, `stops_count=5`), sorted by `arrival_time ASC`.
- `S_HOLON_MALL -> S_HOLON_JUNCTION` (`08:00`, `2026-12-24`): returned both lines `189` and `173` ranked deterministically.
- Saturday calendar (`S_HOLON_MALL -> S_TLV_AZRIELI`, `2026-12-26`) and transfer-only pair (`S_HOLON_MALL -> S_TLV_SAVIDOR`, `2026-12-24`): `200` with `itineraries=[]`.
- Errors verified: same origin/dest -> `400`, invalid `departure_time` (`25:99`, `24:00`, `abc`, `12:60`) -> `400`, invalid `date` (`2026-13-40`) -> `400`, unknown origin/dest -> `404`.
- Regressions across `/api/health`, `/api/stops`, `/api/search`, `/api/routes/R189`, and `/api/stops/S_HOLON_MALL/arrivals` all returned `200`.

### Completed `PLAN.md` Items
- `[x]` **Day 5 — Commit 9:** Implement 0-transfer (direct trip) A-to-B route search service and expose `GET /api/plan`.

### Next Steps (For Next Session)
1. Commit Day 5 — Commit 9 changes: `feat(routing): implement 0-transfer direct trip planner and /api/plan endpoint`.
2. Execute **Day 5 — Commit 10**: Extend routing engine to 1-transfer BFS/Dijkstra supporting same-stop transfers and nearby walking transfers (up to 400m Haversine + 2 min buffer).

---

## Session 10 — 2026-12-24 (Day 5 — Commit 10: 1-Transfer BFS/Dijkstra Routing with Walking Transfers)

### Summary & Decisions
- Completed **Phase 2: Backend Development** by extending `backend/app/services/routing.py` to support 1-transfer itineraries matching `openspec/specs/routing-engine.md` §2.4 and Assumption A4:
  - Added `haversine_meters` and constants `MAX_WALK_METERS = 400.0`, `WALK_SPEED_MPS = 1.2`, `MIN_TRANSFER_BUFFER_SECONDS = 120`.
  - Implemented `find_one_transfer_itineraries`:
    - Expands Leg 1 from `origin` and prunes to earliest arrival per `(intermediate_stop, route_id_1)`.
    - Generates same-stop transfer edges (`0m` walk + `2 min` buffer) and nearby walking transfer edges (`<= 400m` Haversine, `ceil(dist / 1.2)` walk time + `2 min` buffer).
    - Completes Leg 2 on distinct routes (`route_id_2 != route_id_1`) and deduplicates by `(route_id_1, route_id_2)` keeping earliest arrival and shortest walk.
  - Updated `plan_trip` to merge 0-transfer and 1-transfer candidates and sort deterministically by `(arrival_seconds, transfers, total_minutes, departure_time, tie_key)`.

### Files Created & Modified
- Modified:
  - `backend/app/services/routing.py`
  - `PLAN.md` (checked off Day 5 — Commit 10)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off 1-transfer routing task)
  - `CONTEXT.md` (this Session 10 log)

### Verification Results
- Same-stop 1-transfer (`S_HOLON_MALL -> S_TLV_SAVIDOR`, `08:00`, `2026-12-24`): `08:00:00 -> 08:31:00` via `189 -> 1` transferring at `S_HOLON_JUNCTION` with `>= 120s` buffer.
- Walking 1-transfer (`S_RISHON_CBS -> S_TLV_DIZENGOFF`, `08:00`, `2026-12-24`): `08:06:20 -> 08:51:00` via `173 -> walk (S_HOLON_SOKOLOV -> S_HOLON_SOKOLOV_NEAR, 192m, 3min) -> 74`.
- Direct routes remain ranked first when available (`transfers=0`); Saturday empty result, `400`, and `404` checks passed.

### Completed `PLAN.md` Items
- `[x]` **Day 5 — Commit 10:** Extend routing engine to 1-transfer BFS/Dijkstra with same-stop and 400m walking transfers.

### Next Steps (For Next Session)
1. Start **Phase 3 — Day 6 — Commit 11**: Build responsive mobile-first app shell (`100dvh` Leaflet + OpenStreetMap canvas, floating header container, collapsible bottom sheet / desktop side panel).

---

## Session 11 — 2026-12-24 (Day 6 — Commit 11: Mobile-First Leaflet OpenStreetMap Shell & Responsive Panel)

### Summary & Decisions
- Started **Phase 3: UI / Frontend Development** matching `openspec/specs/frontend-ui.md` §2:
  - Installed `leaflet` and `lucide-react` in `frontend/`.
  - Created `frontend/src/components/MapCanvas.jsx` rendering a full-bleed `h-dvh w-full` Leaflet + OpenStreetMap map with `zoomControl` at `bottomright`, `onViewportChange` hook ready for Commit 12, React StrictMode cleanup (`map.remove()`), and `leaflet/dist/leaflet.css`.
  - Created `frontend/src/components/FloatingHeader.jsx` with floating search input shell and compact action pills (`Static`/`Live`, `Plan`, `EN`/`עב`) using RTL-safe Tailwind logical utilities (`start-*`, `text-start`).
  - Created `frontend/src/components/ResponsivePanel.jsx` providing a collapsible mobile bottom sheet (`h-28` peek / `h-[56dvh]` expanded) and desktop floating side panel (`md:start-4 md:top-32 md:bottom-4 md:w-96`).
  - Updated `frontend/src/index.css` and `frontend/src/App.jsx` composing the full-bleed shell with bilingual `COPY` (`he`/`en`), dynamic `dir`/`lang` sync, and `/api/health` + `/api/config` bootstrap via `AbortController`.

### Files Created & Modified
- Created:
  - `frontend/src/components/MapCanvas.jsx`
  - `frontend/src/components/FloatingHeader.jsx`
  - `frontend/src/components/ResponsivePanel.jsx`
- Modified:
  - `frontend/package.json`, `frontend/package-lock.json`
  - `frontend/src/index.css`
  - `frontend/src/App.jsx`
  - `PLAN.md` (checked off Day 6 — Commit 11)
  - `openspec/changes/001-mvp-foundation/tasks.md` (checked off mobile-first shell task)
  - `CONTEXT.md` (this Session 11 log)

### Verification Results
- `npm run build` succeeded cleanly (`dist/index.html`, `dist/assets/index-2phFvRY4.css`, `dist/assets/index-DdOUHIBz.js`).
- `git status --short -u` confirmed zero `node_modules/` or `dist/` artifacts tracked.

### Completed `PLAN.md` Items
- `[x]` **Day 6 — Commit 11:** Build responsive mobile-first Leaflet + OpenStreetMap shell and panel.

### Next Steps (For Next Session)
1. Commit Day 6 — Commit 11 changes: `feat(ui): build mobile-first Leaflet OpenStreetMap shell and responsive panel`.
2. Execute **Day 6 — Commit 12**: Implement `useViewportStops` hook with `300ms` debounce, `AbortController` cancellation, `min_stop_zoom` zoom prompt, and interactive stop markers.

---

## Session 12 — 2026-12-24 (Day 6 — Commit 12: Debounced Viewport Stop Loading & Interactive Markers)

### Summary & Decisions
- Added `frontend/src/services/api.js` with shared `requestJson`, `fetchHealth`, `fetchConfig`, `fetchViewportStops`, and bilingual localization helpers.
- Added `frontend/src/hooks/useDebounce.js` and `frontend/src/hooks/useViewportStops.js` (`300ms` debounce, `AbortController` cancellation, `min_stop_zoom` client guard, `max_viewport_stops` cap).
- Updated `MapCanvas.jsx` with dedicated `stopsLayerRef` rendering interactive `L.circleMarker` stop markers with tooltips, selection highlight, and smooth `flyTo`.
- Wired zoom-in prompt pill, truncation badge, and stop selection state into `App.jsx`.

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 6 — Commit 12:** Implement `useViewportStops` hook with `300ms` debounce, `AbortController`, zoom prompt, and interactive stop markers.

---

## Session 13 — 2026-12-24 (Day 7 — Commit 13: Floating SearchBar for Stops & Lines)

### Summary & Decisions
- Added `searchTransit` to `frontend/src/services/api.js`.
- Created `frontend/src/components/SearchBar.jsx` with `250ms` debounced `GET /api/search` lookup, `AbortController`, separate **Lines** (colored badge) and **Stops** (localized name + stop code) sections, clear button, loading/empty/error states, `Escape` and outside-click close.
- Wired `SearchBar` into `FloatingHeader.jsx` and selection callbacks into `App.jsx` (pans/zooms map on stop selection and opens panel).

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 7 — Commit 13:** Implement floating `SearchBar` for stops and transit lines.

---

## Session 14 — 2026-12-24 (Day 7 — Commit 14: Stop Arrivals Board & Map Route Polyline Overlay)

### Summary & Decisions
- Added `fetchStopArrivals` and `fetchRouteDetail` to `frontend/src/services/api.js`.
- Created `frontend/src/components/ArrivalsBoard.jsx` showing localized stop details, explicit data-source badge (`static` / `live` / amber `fallback` warning), manual refresh, star & plan slots, and clickable upcoming arrivals ("Now" / "In X min").
- Created `frontend/src/components/RouteDetailView.jsx` with colored route badge, direction tabs, and clickable ordered stops list.
- Updated `MapCanvas.jsx` with dedicated `routeLayerRef` rendering `L.polyline`, stop dots, and `fitBounds`.
- Updated `ResponsivePanel.jsx` and `App.jsx` to switch between home overview, `ArrivalsBoard`, and `RouteDetailView`.

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 7 — Commit 14:** Implement `ArrivalsBoard` and map route polyline overlay.

---

## Session 15 — 2026-12-24 (Day 8 — Commit 15: A-to-B Route Planner View)

### Summary & Decisions
- Added `fetchTripPlan` to `frontend/src/services/api.js`.
- Created `frontend/src/components/RoutePlanner.jsx` with origin/destination stop autocomplete pickers, "Use selected stop" shortcut, Swap button, departure time/date inputs, `GET /api/plan` integration, loading/error/empty states, and ranked 0/1-transfer itinerary cards showing transit and walking legs.
- Wired `plannerOpen` and `plannerOrigin` into `App.jsx` from both `FloatingHeader` and `ArrivalsBoard`.

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 8 — Commit 15:** Implement `RoutePlanner` view for 0- and 1-transfer itineraries.

---

## Session 16 — 2026-12-24 (Day 8 — Commit 16: `localStorage` Persistence for Favorites & Recents)

### Summary & Decisions
- Completed **Phase 3: UI / Frontend Development** (all Commits 11–16):
  - Created `frontend/src/hooks/useLocalStorage.js` with resilient JSON read/write and versioned keys (`moovit_lite_favorites_v1`, `moovit_lite_recents_v1`, `MAX_RECENT_SEARCHES = 8`) per OpenSpec Assumption A6.
  - Created `frontend/src/components/FavoritesAndRecents.jsx` displaying 1-tap Favorite Stops (with unstar) and deduplicated Recent Searches (stops & lines, with clear action) in the default panel view.
  - Wired `favorites` (`toggleFavorite`) into `ArrivalsBoard` and `recents` (`pushRecent`) into `SearchBar` selection handlers in `App.jsx`.
  - Restarted the live FastAPI backend daemon on port `8001` so all Phase 2 endpoints are active alongside the Vite dev server on `http://127.0.0.1:5174`.

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 8 — Commit 16:** Persist favorite stops and recent search history in `localStorage`.

### Next Steps (For Next Session)
1. Commit Day 8 — Commit 16 changes: `feat(ui): persist favorite stops and recent search history in localStorage`.
2. Start **Phase 4 — Day 9 — Commit 17**: Implement `LiveStrideProvider` (`httpx` async client with 3s timeout) querying Open Bus Stride API and automatic graceful fallback to `StaticSQLiteProvider` in `ProviderManager`.

---

## Session 17 — 2026-12-27 (Day 9 — Commit 17: `LiveStrideProvider` & Automatic Static Fallback)

### Summary & Decisions
- Started **Phase 4: Integration** matching `openspec/specs/transit-api.md` §2:
  - Created `backend/app/providers/live_stride.py` implementing `LiveStrideProvider` with async `httpx` client, configurable Open Bus Stride base URL and timeout (default `3.0s`), optional injected client for deterministic tests, local route enrichment (`route_id`/`route_color`), strict payload parsing (`live_parse_error`), and `LiveDataUnavailableError` (`no_live_data`) on empty arrivals.
  - Exported `LiveStrideProvider` in `backend/app/providers/__init__.py` and wired it into `get_provider_manager()` in `backend/app/routers/stops.py`.

### Verification Results
- Offline verification via `httpx.MockTransport` verified all 6 scenarios: healthy `live` enriched with local `R189`/`2563EB`, `ReadTimeout` -> `fallback` (`live_api_timeout`), HTTP `503` -> `fallback` (`live_api_error`), empty list -> `fallback` (`no_live_data`), malformed JSON -> `fallback` (`live_parse_error`), and unknown stop -> `404`.

### Completed `PLAN.md` Items
- `[x]` **Day 9 — Commit 17:** Implement `LiveStrideProvider` with timeout and automatic fallback to `StaticSQLiteProvider`.

---

## Session 18 — 2026-12-27 (Day 9 — Commit 18: Runtime ModeToggle & Fallback Status Badge)

### Summary & Decisions
- Created `frontend/src/components/ModeToggle.jsx` providing an accessible segmented `radiogroup` (`Static` / `Live`) and compact amber fallback warning badge when `mode === "live"` degrades to `"fallback"`.
- Updated `FloatingHeader.jsx`, `ArrivalsBoard.jsx`, and `App.jsx` to sync `activeDataSource` live from `/arrivals` and display localized fallback reason labels (`live_api_timeout`, `live_api_error`, `live_parse_error`, `no_live_data`, `live_provider_not_configured`).

### Verification Results
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 9 — Commit 18:** Add runtime `ModeToggle` (`Static` / `Live`) and fallback status badge.

---

## Session 19 — 2026-12-27 (Day 10 — Commit 19: Bilingual `I18nContext` & RTL/LTR Dictionaries)

### Summary & Decisions
- Created `frontend/src/i18n/he.json`, `frontend/src/i18n/en.json` (100% key parity), and `frontend/src/i18n/I18nContext.jsx` implementing priority: manual user toggle > `VITE_DEFAULT_LANG` > `/api/config` `default_lang` > `"he"`, syncing `document.documentElement.lang` and `dir` (`rtl` / `ltr`).
- Wrapped `<App />` in `<I18nProvider>` in `frontend/src/main.jsx`.
- Refactored `App.jsx`, `FloatingHeader.jsx`, `ModeToggle.jsx`, `SearchBar.jsx`, `ResponsivePanel.jsx`, `ArrivalsBoard.jsx`, `RouteDetailView.jsx`, `RoutePlanner.jsx`, `FavoritesAndRecents.jsx`, and `MapCanvas.jsx` to consume `useI18n()` directly with zero hardcoded UI strings.

### Verification Results
- Verified `he.json` and `en.json` key parity (`0` missing keys either direction).
- `npm run build` exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 10 — Commit 19:** Implement `I18nContext` (`he.json`, `en.json`), instant toggle, and `DEFAULT_LANG` initialization.

---

## Session 20 — 2026-12-27 (Day 10 — Commit 20: Unified Error Banners, Loading Skeletons & Map-to-Sheet Sync)

### Summary & Decisions
- Completed **Phase 4: Integration** (all Commits 17–20):
  - Created `frontend/src/components/ErrorBanner.jsx` (`role="alert"`, Retry & Dismiss actions) and `frontend/src/components/LoadingSkeleton.jsx` (`row` and `card` variants).
  - Updated `ArrivalsBoard.jsx`, `RouteDetailView.jsx`, `RoutePlanner.jsx`, and `App.jsx` to use unified loading skeletons and retryable error banners.
  - Updated `MapCanvas.jsx` to accept the full `selectedStop` object (keeping stops chosen via Search/Favorites/Planner highlighted even outside the current viewport fetch) and handle `resize` via `map.invalidateSize()`.
  - Restarted the live FastAPI backend daemon on port `8001` so `LiveStrideProvider` is active alongside the frontend.

### Verification Results
- `npm run build` exited `0` cleanly.
- Verified live `GET http://127.0.0.1:8001/api/stops/S_HOLON_MALL/arrivals?mode=live` returns HTTP `200` (`live` or graceful `fallback`, never `500`).

### Completed `PLAN.md` Items
- `[x]` **Day 10 — Commit 20:** Complete unified error banners, loading skeletons, and map-to-sheet synchronization.

### Next Steps (For Next Session)
1. Commit Day 10 — Commit 20 changes: `feat(integration): wire end-to-end loading, error handling, and localized data rendering`.
2. Start **Phase 5 — Day 11 — Commit 21**: Add `pytest` unit tests for GTFS time parsing (`>= 24:00:00`), weekday/weekend calendar filtering, `seed_db.py`, and `trim_gtfs.py`.

---

## Session 21 — 2026-12-27 (Day 11 — Commit 21: Backend `pytest` Unit Tests)

### Summary & Decisions
- Started **Phase 5: Testing & Quality Assurance**:
  - Created `backend/tests/__init__.py` and `backend/tests/conftest.py` with isolated temporary DB fixtures (`seeded_db_path`, `api_client`).
  - Created `backend/tests/test_db_and_gtfs_unit.py` covering GTFS time parsing/formatting (including `>= 24:00:00` and invalid inputs), after-midnight window helpers, SQLite schema/indexes/FKs, Israeli week calendar lookup, `seed_database` invariants, and `trim_gtfs_to_sqlite` (directory + nested UTF-8 BOM `.zip` + `calendar_dates.txt` synthesis + error validation).

### Verification Results
- `pytest -v`: all unit tests passed with 0 failures and 0 skipped.

### Completed `PLAN.md` Items
- `[x]` **Day 11 — Commit 21:** Add `pytest` unit tests for GTFS parsing, calendars, `seed_db.py`, and `trim_gtfs.py`.

---

## Session 22 — 2026-12-27 (Day 11 — Commit 22: Backend `pytest` Integration Tests)

### Summary & Decisions
- Created `backend/tests/test_api_integration.py` testing all FastAPI endpoints end-to-end against isolated seeded temporary SQLite DBs: `/health` (connected & `not_initialized`), `/config` + CORS, `/stops` (viewport bbox, zoom guard, cap, `422`), `/search` (HE/EN, ranking, `%` safety, `422`), `/routes/{route_id}` (`shape` & `stops` fallback, `404`), `/stops/{stop_id}/arrivals` (Israeli calendars, after-midnight normalization, `404`/`422`), Live-to-Static fallback via `httpx.MockTransport` (`live`, `live_api_timeout`, `live_api_error`, `no_live_data`, `live_parse_error`), and `/plan` (0-transfer, 1-transfer same-stop, 1-transfer walking `192m`, Saturday empty, `400`/`404`).

### Verification Results
- `pytest -v`: full backend unit + integration suite passed (0 failures, 0 skipped).

### Completed `PLAN.md` Items
- `[x]` **Day 11 — Commit 22:** Add `pytest` integration tests for API endpoints and live fallback.

---

## Session 23 — 2026-12-27 (Day 12 — Commit 23: Frontend `Vitest` Component Tests)

### Summary & Decisions
- Installed `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`, and `@testing-library/user-event` in `frontend/`.
- Added `"test": "vitest run"` and `"test:watch": "vitest"` to `frontend/package.json` and configured `test` in `frontend/vite.config.js` with `jsdom` + `src/__tests__/setup.js`.
- Created 5 component test suites covering `SearchBar`, `ArrivalsBoard`, `ModeToggle`, `RoutePlanner`, and `I18nContext`/dictionaries.

### Verification Results
- `npm test`: all 5 Vitest test files passed (0 failures, 0 skipped).

### Completed `PLAN.md` Items
- `[x]` **Day 12 — Commit 23:** Add `Vitest` + React Testing Library tests for search, arrivals, mode toggle, planner, and i18n.

---

## Session 24 — 2026-12-27 (Day 12 — Commit 24: QA Polish — RTL Mirroring, Contrast & Mobile Sheet)

### Summary & Decisions
- Completed **Phase 5: Testing & Quality Assurance** (all Commits 21–24):
  - **RTL mirroring:** Updated `MapCanvas.jsx` so Leaflet zoom controls mirror dynamically (`bottomleft` in RTL, `bottomright` in LTR) avoiding overlap with the side panel. Updated `RoutePlanner.jsx` to mirror stop arrows (`←` in RTL, `→` in LTR) and isolate numeric time ranges with `dir="ltr"`. Isolated arrival time in `ArrivalsBoard.jsx` with `dir="ltr"`.
  - **WCAG AA contrast & focus:** Replaced low-contrast `text-slate-400` / `placeholder:text-slate-400` labels and hints with `text-slate-600` / `placeholder:text-slate-500` across `SearchBar`, `RoutePlanner`, `ArrivalsBoard`, `RouteDetailView`, and `FavoritesAndRecents`; added visible `focus-visible` rings on key interactive controls (`FloatingHeader`, `ModeToggle`, `ResponsivePanel`, `SearchBar`, `RouteDetailView`).
  - **Mobile bottom sheet:** Enlarged touch target on the handle (`min-h-11`), added `overscroll-contain` scroll containment, and adjusted expanded sheet height (`h-[64dvh] max-h-[72dvh]`) with `pb-6` breathing room.

### Verification Results
- Backend `pytest -v`: **29 passed**, 0 failed, 0 skipped.
- Frontend `npm test`: **5 test files / 9 tests passed**, 0 failed, 0 skipped.
- Frontend `npm run build`: exited `0` cleanly.

### Completed `PLAN.md` Items
- `[x]` **Day 12 — Commit 24:** QA polish for RTL layout mirroring, contrast, and responsive sheet behavior.

### Next Steps (For Next Session)
1. Commit Day 12 — Commit 24 changes: `fix(qa): polish RTL layout mirroring, contrast, and responsive sheet behavior`.
2. Start **Phase 6 — Day 13 — Commit 25**: Finalize dev (`he`) vs prod (`en`) `DEFAULT_LANG` configs and perform security/Git tracking audit.

---

## Session 25 — 2026-12-27 (Real-Place Search & Routing Fix: HIT Holon + Geocoding)

### Problem Reported by User
- Searching for `"המכון הטכנולוגי בחולון"` or `"HIT"` returned no results because:
  1. The app only searched the 14-stop local seed SQLite table (no place/address geocoding layer), and HIT wasn't in the seed stops.
  2. Hebrew single-letter prefixes (`ה`/`ב`/`ל`/`מ`/`ו`) broke literal SQL `LIKE` matching (e.g., `"המכון הטכנולוגי בחולון"` vs `"מכון טכנולוגי חולון"`).

### Summary of Fixes
- Added stop `S_HOLON_HIT` (`20206`, `"מכון טכנולוגי חולון (HIT) / גולומב"`, `32.0148, 34.7734`) to `backend/scripts/seed_db.py` on routes `R189` (both dirs), `R74`, and `R489`, and re-seeded `backend/data/moovit_lite.db` (15 stops).
- Added `backend/app/services/geocoding.py` with:
  - Curated bilingual corridor landmarks (`CORRIDOR_LANDMARKS`, including `LM_HIT_HOLON` with `"HIT"`, `"המכון הטכנולוגי בחולון"`, `"holon institute of technology"`, `"גולומב 52"` aliases).
  - Non-destructive Hebrew prefix-tolerant matching (`tokens_match_hebrew` preserving root letters like `מ` in `מכון`).
  - OpenStreetMap Photon live geocoding fallback (`timeout=2.0s`, corridor bounding-box filter, 80m dedupe, graceful error fallback).
- Extended `SearchResponse` with `places: list[PlaceResult]`, made `GET /api/search` async to combine stops, routes, and places, and applied `tokens_match_hebrew` fallback in `search_transit`.
- Extended `GET /api/plan` (`routing.py` & `routers/plan.py`) to accept place coordinates `(origin_lat, origin_lon, origin_name)` / `(destination_lat, destination_lon, destination_name)`, resolving up to 3 nearest stops within `2500m` and adding access/egress `walk` legs.
- Updated frontend (`api.js`, `he.json`/`en.json`, `SearchBar.jsx`, `FloatingHeader.jsx`, `RoutePlanner.jsx`, `MapCanvas.jsx`, `App.jsx`) to display **Places & Addresses** in search, show a Place card with 1-click **"Plan route here" / "Plan from here"** + nearby stops, highlight selected places on the map, and allow picking stops OR places in `RoutePlanner`.
- Synced `openspec/specs/transit-api.md`, `openspec/specs/routing-engine.md`, and `openspec/specs/frontend-ui.md`.

### Verification Results
- Backend `pytest -v`: **30 passed** (including `HIT`, `"המכון הטכנולוגי בחולון"`, place-coordinate `/api/plan`, and mocked Photon geocoding).
- Frontend `npm test`: **5 test files / 9 tests passed**.
- Frontend `npm run build`: exited `0`.

---

## Session 26 — 2026-12-27 (Real Israeli MoT GTFS Import, Universal Geocoding & Step-by-Step UX)

### Summary & Decisions
- Downloaded official Israeli Ministry of Transport GTFS archive (`israel-public-transportation.zip`, 144.8 MB, updated `2026-12-26`) and trimmed it atomically via `backend/scripts/trim_gtfs.py` into `backend/data/moovit_lite.db` (gitignored), then deleted the raw zip:
  - **3,353** real stops
  - **2,038** real routes (with deterministic high-contrast palette colors when GTFS `route_color` is blank)
  - **5,960** calendars
  - **83,290** trips
  - **2,325,948** stop_times
  - **1,467,119** shape points
  - Zero foreign-key violations.
- Upgraded `backend/app/services/geocoding.py` to combine curated bilingual landmarks with OpenStreetMap **Photon** + **Nominatim** fallback (Hebrew prefix retry, corridor bbox filter, 80m dedupe).
- Optimized `backend/app/services/routing.py` for real-GTFS scale: SQL spatial bbox pre-filtering in `find_nearest_stops`, fast bounding-box pre-filter for `<= 400m` walking transfers, destination-anchored Leg 2 scan, and 2-hour initial search window with automatic full-day fallback.
- Upgraded `RoutePlanner.jsx`, `MapCanvas.jsx`, `App.jsx`, and `he.json`/`en.json`:
  - 1-click **"My location" / "המיקום שלי"** GPS origin button (with map-center fallback).
  - Auto-search when clicking **"תכנן מסלול לכאן"** on any searched place/address.
  - Explicit step-by-step instructions: `"לך ברגל לתחנת [שם] (X מ', ~Y דק')"`, `"עלה בתחנת [עלייה] ← רד בתחנת [ירידה]"`, `"לך ברגל ליעד: [יעד] (X מ', ~Y דק')"`.
  - Full journey overlay on Leaflet (`activeItinerary`): dashed green walk polylines + solid colored transit polylines + stop dots + `fitBounds`.

### Verification Results
- Backend `pytest -v`: **30 passed**.
- Frontend `npm test`: **5 test files / 9 tests passed**.
- Frontend `npm run build`: exited `0`.
- `git status --short -u` confirmed `moovit_lite.db` and `.zip` are ignored by `.gitignore`.

### Geolocation Update (User Location as Default Origin)
- Added `frontend/src/hooks/useUserLocation.js` (`useUserLocation`, `CORRIDOR_BOUNDS`, `isInsideCorridor`): one-shot non-blocking `navigator.geolocation.getCurrentPosition` lookup on mount (no continuous background tracking) with `requestLocation({ onSuccess, onError })`.
- Added `locateMeAria` and `locationDeniedHint` to `frontend/src/i18n/he.json` and `en.json` (`88` keys, 100% parity).
- Updated `frontend/src/components/MapCanvas.jsx` with `userLayerRef` rendering a translucent blue halo + crisp white-bordered blue "You are here" dot (`t("myLocation")` tooltip).
- Updated `frontend/src/App.jsx` to auto-center once inside the corridor (`31.90–32.16`, `34.70–34.90`, guarding against `/api/config` overriding GPS), render a floating RTL-safe Locate Me button above Leaflet zoom controls with a dismissible hint on permission denial, and default `handleOpenPlanner` origin to `userLocation` (falling back to `mapCenter` only when unavailable/denied).
- Updated `frontend/src/components/RoutePlanner.jsx` to accept `userLocation` and auto-populate `"My location"` as Origin once when no explicit origin is provided, without overwriting a manually cleared input.
- Synced `openspec/specs/frontend-ui.md` and added a geolocation test in `frontend/src/__tests__/RoutePlanner.test.jsx`.
- Re-verified: `I18N_PARITY_OK 88`, frontend `npm test` (**5 test files / 10 tests passed**), frontend `npm run build` exited `0`, backend `pytest -v` (**30 passed, 1 warning**).
- Fixed search dropdown overlap and duplicate clear button: raised `FloatingHeader` to `z-[1100]`, lowered `ResponsivePanel` to `z-[990]` (`md:top-[8.25rem]`), converted `SearchBar` results list from `absolute` to in-flow (`max-h-[min(22rem,55dvh)] overscroll-contain`) so the header card expands cleanly without overlapping action pills or being clipped by the panel, and hid native `input[type="search"]` WebKit cancel/decoration buttons in `frontend/src/index.css`.
- Added road-accurate GTFS bus polylines and intermediate stops for planned itineraries:
  - Backend models (`transit.py`, `__init__.py`): added `LegStop(StopBase)` and extended `TransitLeg` with `polyline: list[list[float]]` and `stops: list[LegStop]`.
  - Backend routing (`routing.py`): added `_load_leg_stops`, monotonic forward `_clip_shape_to_stops`, and request-cached `_enrich_itineraries_geometry` on top-ranked itineraries only (with unshaped / >500m divergence fallback to ordered stop coordinates).
  - Frontend i18n (`he.json`, `en.json`): added `showLegStops`, `hideLegStops`, `boardStopLabel`, `alightStopLabel`, `transferStopLabel` (`93` keys, 100% parity).
  - Frontend map (`MapCanvas.jsx`): renders white-cased road-accurate bus polylines, dashed direct walk polylines + destination pin, intermediate stop dots with name/time tooltips, prominent boarding/transfer/alighting markers, and temporarily hides background viewport stops during itinerary view.
  - Frontend planner (`RoutePlanner.jsx`, `App.jsx`): added collapsible `"Show X stops"` / `"הצג X תחנות"` timeline per transit leg; clicking any stop pans/zooms the map onto it via `onFocusStop` without closing the planner.
  - Synced `openspec/specs/routing-engine.md` and `openspec/specs/frontend-ui.md`, added shaped (`R189`) + unshaped (`R204`) backend tests and expandable-timeline Vitest test.
  - Verified: `I18N_PARITY_OK 93`, backend `pytest -v` (**30 passed**), frontend `npm test` (**5 files / 11 tests passed**), `npm run build` exited `0`; restarted live backend on port `8001` and smoke-tested real GTFS `/api/plan` (`1242ms`, Line 19: `119` shape pts / `12` stops, Line 71: `139` shape pts / `12` stops, Line 204: `118` shape pts / `11` stops, `d_start=0.0m`, `d_end<=4.8m`).
- Upgraded routing engine to compare exact stops against faster nearby-stop + walking alternatives (`<= 900m`) for **both** stops and places:
  - Backend routing (`routing.py`): added `MAX_NEARBY_WALK_METERS = 900.0`, `find_nearby_candidate_stops` (with spatial cell spreading so distant corridors like HIT/Begin stay represented), batched multi-stop SQL `_find_direct_multi_stop` / `_find_one_transfer_multi_stop`, door-to-door ranking `(final_arr_sec, transfers, total_walk_m, ...)`, and `_select_diverse_itineraries` guaranteeing a low-walk (`<= 300m`) or direct comparison slot.
  - Frontend i18n & UI (`he.json`, `en.json`, `RoutePlanner.jsx`): added `fastestBadge` and `totalWalkBadge` (`95` keys, 100% parity) displayed on itinerary cards for instant time-vs-walking comparison.
  - Synced `openspec/specs/routing-engine.md` and `openspec/specs/frontend-ui.md`; added `S_HOLON_MALL -> S_WOLFSON` via walk to `S_HOLON_HIT` + `R74` integration test.
  - Verified: `I18N_PARITY_OK 95`, backend `pytest -v` (**30 passed**), frontend `npm test` (**5 files / 11 tests passed**), `npm run build` exited `0`; restarted live backend on port `8001` and smoke-tested real GTFS `רוטשילד 50, ראשון לציון -> קניון חולון` (`1437ms`): Option 0 direct Line `77` + `716m` walk (`38m`, fastest) vs Option 4 low-walk `20 -> 73` (`49m`, `256m` total walk).

---

## Session 27 — 2026-12-28 (Day 13 — Commit 25: Dev/Prod `DEFAULT_LANG` Configs & Security Audit)

### Summary & Decisions
- Added safe production environment templates with zero secrets: `.env.production.example`, `backend/.env.production.example`, and `frontend/.env.production` (`VITE_DEFAULT_LANG=en`).
- Updated `.gitignore` to allow safe `.env.production.example` and `frontend/.env.production` while keeping real `.env`/`.env.*`, `*.db`, and `*.zip` ignored.
- Documented `GEOCODING_ENABLED`, `GEOCODING_BASE_URL`, and `GEOCODING_TIMEOUT_SECONDS` in `.env.example` and `backend/.env.example`.
- Hardened `backend/app/config.py`: `default_lang` now resolves automatically via `@model_validator` to `"en"` when `APP_ENV=production` and `"he"` otherwise (explicit `DEFAULT_LANG` always wins).
- Tightened CORS in `backend/app/main.py` for this stateless read-only API (`allow_credentials=False`, `allow_methods=["GET", "OPTIONS"]`, `allow_headers=["Accept", "Content-Type"]`) and added `max_length` query guards in `plan.py` and `stops.py`.
- Added unit test `test_settings_default_lang_by_environment` in `backend/tests/test_db_and_gtfs_unit.py`.

### Verification Results
- Backend `pytest -v`: **31 passed, 1 warning**.
- Frontend `npm test`: **5 test files / 11 tests passed** (unaffected by `frontend/.env.production`).
- `git status --short -u` confirmed zero secrets, `.db`, or `.zip` files tracked.

### Completed `PLAN.md` Items
- `[x]` **Day 13 — Commit 25:** Finalize dev/prod `DEFAULT_LANG` configs and security audit.

---

## Session 28 — 2026-12-28 (Day 13 — Commit 26: OpenSpec & `AGENT.md` Synchronization)

### Summary & Decisions
- Synchronized `openspec/project.md`, `openspec/specs/data-ingestion.md`, `openspec/specs/transit-api.md`, `openspec/changes/001-mvp-foundation/design.md`, `proposal.md`, and `AGENT.md` with the final implemented system:
  - Universal geocoding (`geocoding.py`: curated bilingual corridor landmarks + OSM Photon + Nominatim fallback + non-destructive Hebrew prefix tolerance).
  - One-shot browser geolocation (`useUserLocation.js`), explicitly distinguishing it from out-of-scope background tracking.
  - Batched multi-stop `900m` nearby-stop + walking comparisons with low-walk/direct diversity slot, clipped road-accurate GTFS polylines, and `LegStop` intermediate stops.
  - Real Israeli MoT GTFS import metrics (`3,353` stops, `2,038` routes, `83,290` trips, `2.3M` stop_times, `1.47M` shapes) and 15-stop seed dataset (`S_HOLON_HIT`).
  - Accurate file tree including `.env.production.example`, `frontend/.env.production`, and all frontend components/hooks.

### Completed `PLAN.md` Items
- `[x]` **Day 13 — Commit 26:** Synchronize all `openspec/` specifications and `AGENT.md` with the final implemented system.

---

## Session 29 — 2026-12-28 (Day 14 — Commit 27: Comprehensive `README.md`)

### Summary & Decisions
- Wrote `README.md` documenting project features, architecture & request-cycle trust boundaries, tech stack, repository structure, setup & running instructions (both `seed_db.py` and Israeli MoT `trim_gtfs.py` with custom-port guidance), `DEFAULT_LANG` dev/prod config, Dual Data Mode (`Static` / `Live` + fallback contract), REST API summary table, testing/build commands, and Course Modules 4–7 compliance.

### Completed `PLAN.md` Items
- `[x]` **Day 14 — Commit 27:** Write comprehensive `README.md`.

---

## Session 30 — 2026-12-28 (Day 14 — Commit 28: Final Release Verification — All 28/28 Commits Complete!)

### Summary & Final Verification
- All **6 Phases / 14 Days / 28 Commits** in `PLAN.md` and `openspec/changes/001-mvp-foundation/tasks.md` are now complete and checked off.
- **Git & Security Audit:** `GIT_AUDIT_OK` — zero `.db`, `.sqlite`, `.zip`, real `.env`, `node_modules/`, `dist/`, or `.venv/` files tracked.
- **i18n Parity:** `I18N_PARITY_OK 95` (`he.json` and `en.json` match 100%).
- **Backend Automated Tests:** `pytest -v` → **31 passed, 1 warning** (`StarletteDeprecationWarning`).
- **Frontend Automated Tests:** `npm test` → **5 test files / 11 tests passed**.
- **Frontend Production Build:** `npm run build` exited `0` (with `frontend/.env.production` defaulting to `VITE_DEFAULT_LANG=en`).
- **Live Server Smoke Check (`http://127.0.0.1:8001` on real Israeli MoT GTFS DB + CORS for `http://127.0.0.1:5174`):**
  - `GET /api/health` → `200 OK` (`database: "connected"`, `stops_count: 3353`)
  - `GET /api/config` → `200 OK` (`default_lang: "he"`, `default_data_mode: "static"`)
  - `GET /api/stops` → `200 OK` (`count: 150`)
  - `GET /api/search?q=HIT` → `200 OK` (`places: 1`)
  - `GET /api/stops/15699/arrivals?mode=static&limit=5` → `200 OK` (`arrivals: 5`)
  - `GET /api/plan` (`רוטשילד 50, ראשל"צ -> קניון חולון`) → `200 OK` (`itineraries: 5`, `fastest_min: 38`)

### Completed `PLAN.md` Items
- `[x]` **Day 14 — Commit 28:** Full end-to-end verification, production build, and final `CONTEXT.md` summary.

---

## Session 31 — 2026-12-28 (Code Quality, DRY Refactor & Bug-Fix Audit)

### Summary of Fixes & Refactors
- **Backend shared modules (DRY & maintainability):**
  - Created `backend/app/services/geo.py` (`haversine_meters`, `is_in_corridor`, corridor bounds), `backend/app/services/mappers.py` (`DEFAULT_ROUTE_COLOR`, `DatabaseNotInitializedError`, `require_db_path`, `row_to_stop`, `row_to_route`, `get_stop_by_id`), and `backend/app/services/routing_geometry.py` (`enrich_itineraries_geometry` extracted from `routing.py`).
  - Removed ~430 lines of dead legacy single-pair routing code from `routing.py` (`find_direct_itineraries`, `find_one_transfer_itineraries`, `_search_pairs`), consolidated duplicate endpoint spatial queries into `_resolve_endpoint_candidates`, replaced the full `stops` table scan in 1-transfer search with a bbox query + `~400m` spatial grid dict, added identical-coordinate `400` validation, and fixed `global_min_board > upper_bound` early return.
  - Fixed `LiveStrideProvider._parse_arrival_datetime` timezone bug (converting tz-aware ISO timestamps to local naive time instead of UTC so valid live arrivals in Israel aren't dropped) and added `HH:MM(:SS)` midnight rollover handling.
  - Updated `ProviderManager` to re-raise `DatabaseNotInitializedError`, added centralized `@app.exception_handler(DatabaseNotInitializedError)` in `main.py` (removing repeated `try/except` in all 4 routers), optimized `StaticSQLiteProvider` with `_rows_to_candidates`, optimized `search_transit` (skipping numeric fallback + SQL anchor token pre-filter), and cleaned up `geocoding.py` (reusing `geo.py`, `settings.default_center_*`, `_append_unique_places`, Nominatim retry only on 0 raw hits).
- **Frontend shared utilities, bug fixes & decomposition:**
  - Created `frontend/src/utils/format.js` (`formatShortTime`, `normalizeRouteColor`, `normalizeLang`), `frontend/src/utils/geo.js` (`DEFAULT_CENTER`, `DEFAULT_ZOOM`, `CORRIDOR_BOUNDS`, `isInsideCorridor`, `haversineMeters`), and `frontend/src/utils/endpoints.js`.
  - Extracted `PlaceDetailView.jsx`, `StopPicker.jsx` (with cancelled blur timer + `<label htmlFor>`), and `ItineraryCard.jsx` (keyboard-accessible card selection).
  - Fixed `RoutePlanner.executeSearch` un-aborted `AbortController` race/unmount leak and reused `requestLocation`; fixed `ArrivalsBoard` stale stop flash on stop switch; fixed `App.jsx` stale `activeRoute`, slow `/api/config` overwriting manual `dataMode`, and `nearbyStopsForPlace` pre-`flyTo` filter (`<= 2500m`); fixed `SearchBar` wasted pick re-fetch via `suppressNextSearchRef`; fixed `MapCanvas` zoom snap on language toggle via `lastFittedKeyRef` and added `PLACE_ORIGIN` pin; guarded `useUserLocation` with mounted/request-ID refs; validated array shape in `useLocalStorage`; removed unused `showJourneyOnMap` i18n key (`94` keys, 100% parity).
- **Regression tests added:** `test_live_stride_timezone_and_midnight_rollover` + identical-coordinates `400` in `test_api_integration.py`; redundant pick-search check in `SearchBar.test.jsx`.

### Verification Results
- `I18N_PARITY_OK 94`
- Backend `pytest -v`: **32 passed, 1 warning**.
- Frontend `npm test`: **5 test files / 11 tests passed**.
- Frontend `npm run build`: exited `0`.
- Live real-GTFS smoke test on restarted backend (`http://127.0.0.1:8001`): all endpoints `200 OK`; `/api/plan` (`רוטשילד 50 -> קניון חולון`) dropped from **`1437ms` → `365ms`** (~4× faster!).
- Note: Chrome remote debugging (`DevToolsActivePort`) was unavailable, so automated browser QA could not connect yet.
