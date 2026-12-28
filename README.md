# Moovit Lite

A fast, clutter-free, bilingual (**Hebrew RTL / English LTR**) public transit web application for the **Holon / Rishon LeZion / Tel Aviv** corridor. Built with **FastAPI**, **SQLite**, **React (Vite)**, **Tailwind CSS**, and **Leaflet + OpenStreetMap** following strict Spec-Driven & Agentic Software Engineering discipline.

---

## Key Features

- **Viewport-Optimized Map (`Leaflet` + `OpenStreetMap`):**
  - Loads only visible stops inside the active bounding box (`GET /api/stops`), with `zoom >= 13` guard, `limit <= 150` cap, `300ms` move/zoom debounce, and `AbortController` request cancellation.
- **Universal Bilingual Search & Geocoding:**
  - Searches local stops, transit lines, curated corridor landmarks (e.g., `HIT`, `המכון הטכנולוגי בחולון`), and any street/address via OpenStreetMap **Photon** + **Nominatim** fallback with non-destructive Hebrew prefix tolerance.
- **One-Shot Browser Geolocation:**
  - Non-tracking `navigator.geolocation.getCurrentPosition` lookup (`useUserLocation`) renders a blue "You are here" dot, auto-centers once inside the corridor, provides a floating RTL-safe Locate Me button, and automatically populates **My location** as the default origin in the Route Planner (with map-center fallback).
- **Road-Accurate Route Overlays & Stop Timelines:**
  - Planned bus legs render real clipped GTFS `shapes` road polylines (with white contrast casing and stop-coordinate fallback when unshaped), intermediate stop dots with name/time tooltips, prominent boarding/transfer/alighting markers, and an expandable `"Show X stops"` / `"הצג X תחנות"` timeline per leg. Background viewport stops hide temporarily during itinerary view for clarity.
- **Nearby-Stop + Walking Comparisons (`<= 900m`):**
  - Batched multi-stop SQL compares exact stops against faster nearby-stop + walking alternatives around both origin and destination (for stops and places), ranks by true door-to-door arrival time, guarantees a low-walk (`<= 300m`) or direct diversity slot, and surfaces `"Fastest"` / `"הכי מהיר"` and total walking-time badges.
- **Arrivals Board with Israeli Calendar & After-Midnight Support:**
  - Accurately evaluates Sunday–Thursday, shortened Friday, and sparse Saturday schedules plus after-midnight GTFS trips (`00:00–03:59` querying previous service day `>= 24:00:00`).
- **Dual Data Mode (`Static` / `Live` with Graceful Fallback):**
  - Strategy pattern (`TransitDataProvider` + `ProviderManager`) switches at runtime between `StaticSQLiteProvider` and `LiveStrideProvider` (Open Bus Stride API, `3.0s` timeout). Any outage, timeout, HTTP error, or empty/malformed payload degrades transparently to Static SQLite with `data_source: "fallback"` and a visible amber badge.
- **Bilingual RTL/LTR & Local Persistence:**
  - Instant `עב` / `EN` toggle switches `document.documentElement.lang` and `dir` (`rtl` / `ltr`) across `95` parity-verified translation keys using Tailwind logical utilities (`ms-*`, `me-*`, `start-*`, `end-*`, `text-start`).
  - Favorite stops and recent searches (deduplicated, capped at `8`) persist in `localStorage`.

---

## Architecture & Request Cycle

Every user action maps cleanly onto the trust boundaries defined in `openspec/changes/001-mvp-foundation/design.md`:

```text
[Browser: React + Vite + Tailwind + Leaflet (Untrusted)]
    │  HTTP / JSON (300ms debounce + AbortController)
    ▼
[Backend: FastAPI Routers & Pydantic Validation (Authoritative)]
    │
    ├── Static / Live Arrivals ──► ProviderManager (Strategy Pattern)
    │                                ├── mode="static" ──► StaticSQLiteProvider
    │                                └── mode="live"   ──► LiveStrideProvider (3s timeout)
    │                                                         │ error/timeout
    │                                                         ▼
    │                                                fallback to StaticSQLiteProvider
    ├── Stops / Routes / Plan  ──► transit_queries.py & routing.py (parameterized SQL)
    │                                                         ▼
    │                                                [SQLite: backend/data/moovit_lite.db]
    └── Place / Address Search ──► geocoding.py (landmarks + OSM Photon + Nominatim)
```

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn, `httpx` |
| **Database** | Local SQLite (`sqlite3` stdlib) with spatial & schedule B-tree indexes |
| **Static Data** | Deterministic 15-stop seed loader (`seed_db.py`) & streaming Israeli MoT GTFS trimmer (`trim_gtfs.py`) |
| **Live Data** | Open Bus Stride API (with automatic static fallback) |
| **Geocoding** | Curated bilingual landmarks + OpenStreetMap Photon + Nominatim |
| **Frontend** | React 18, Vite 6, Tailwind CSS, Leaflet + OpenStreetMap, `lucide-react` |
| **Testing** | `pytest` (backend unit + integration), `Vitest` + React Testing Library (frontend) |

---

## Repository Structure

```text
SelfProj/
├── AGENT.md                          # Agent engineering rules & conventions
├── PLAN.md                           # 14-day (28-commit) phased roadmap
├── CONTEXT.md                        # Running session log & audit trail
├── README.md                         # This guide
├── .gitignore                        # Excludes .env, *.db, GTFS zips, node_modules, .venv
├── .env.example                      # Safe local dev template (DEFAULT_LANG=he)
├── .env.production.example           # Safe production template (DEFAULT_LANG=en)
├── openspec/                         # Spec-Driven Development source of truth
│   ├── project.md                    # Framing (4 deliverables) & explicit assumptions
│   ├── specs/                        # data-ingestion, transit-api, routing-engine, frontend-ui
│   └── changes/001-mvp-foundation/   # proposal.md, design.md, tasks.md
├── backend/
│   ├── .env.example / .env.production.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py, config.py, db.py
│   │   ├── models/                   # Pydantic schemas (incl. LegStop, PlaceResult)
│   │   ├── providers/                # base, static_sqlite, live_stride, manager
│   │   ├── services/                 # transit_queries, geocoding, routing
│   │   └── routers/                  # stops, search, routes, plan
│   ├── scripts/                      # seed_db.py, trim_gtfs.py
│   ├── data/                         # Local moovit_lite.db (gitignored)
│   └── tests/                        # pytest unit & integration suites
└── frontend/
    ├── .env.example / .env.production
    ├── package.json, vite.config.js, tailwind.config.js
    └── src/
        ├── App.jsx, config.js, main.jsx, index.css
        ├── i18n/                     # I18nContext.jsx, he.json, en.json
        ├── services/api.js
        ├── hooks/                    # useViewportStops, useUserLocation, useDebounce, useLocalStorage
        ├── components/               # MapCanvas, FloatingHeader, SearchBar, ResponsivePanel, ArrivalsBoard,
        │                             # RouteDetailView, RoutePlanner, ModeToggle, FavoritesAndRecents,
        │                             # ErrorBanner, LoadingSkeleton
        └── __tests__/                # Vitest + RTL component tests
```

---

## Setup & Running Locally

### 1. Backend Environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(On macOS/Linux use `source .venv/bin/activate`.)*

### 2. Initialize SQLite Database (Choose Option A or B)

**Option A — Zero-Config Seed Dataset (instant, recommended for dev & tests):**
```powershell
cd backend
python -m scripts.seed_db
```
Loads `15` deterministic bilingual stops (including `S_HOLON_HIT`), shaped routes, unshaped fallback route `R204`, weekday/Friday/Saturday calendars, and after-midnight (`>= 24:00:00`) trips into `backend/data/moovit_lite.db`.

**Option B — Real Israeli MoT GTFS Feed (`data.gov.il`):**
Download `israel-public-transportation.zip` from `https://gtfs.mot.gov.il/gtfsfiles/israel-public-transportation.zip` (do **not** commit the `.zip` or `.db`!), then run the streaming corridor trimmer:
```powershell
cd backend
python -m scripts.trim_gtfs data\israel-public-transportation.zip
```
Verified against the full Israeli MoT archive, producing **`3,353` stops**, **`2,038` routes**, **`5,960` calendars**, **`83,290` trips**, **`2,325,948` stop_times**, and **`1,467,119` shape points** with zero foreign-key violations. Optional CLI flags filter a custom bounding box (defaults to `31.94–32.12`, `34.73–34.86`).

### 3. Run Backend Server

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 4. Run Frontend Dev Server

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

> **Custom Ports Tip:** If ports `8000` or `5173` are occupied locally, run FastAPI on `8001` with `CORS_ORIGINS='http://localhost:5174,http://127.0.0.1:5174'` and Vite on `5174` with `VITE_API_BASE_URL='http://127.0.0.1:8001'`.

---

## Environment Configuration (`DEFAULT_LANG`)

No secrets are required or committed. Safe templates are provided in `.env.example`, `.env.production.example`, `backend/.env.example`, `backend/.env.production.example`, `frontend/.env.example`, and `frontend/.env.production`.

| Environment | `APP_ENV` | `DEFAULT_LANG` / `VITE_DEFAULT_LANG` | Initial Direction |
| --- | --- | --- | --- |
| **Local Development** | `development` | `he` | Hebrew (`dir="rtl"`) |
| **Production** | `production` | `en` | English (`dir="ltr"`) |

Language priority: **Manual user toggle > `VITE_DEFAULT_LANG` > `/api/config` `default_lang` > `"he"`**.
On the backend, if `DEFAULT_LANG` is unset, `Settings.resolve_default_lang` automatically resolves `"en"` when `APP_ENV=production` and `"he"` otherwise.

Key optional variables:
- `DB_PATH` (default `data/moovit_lite.db`)
- `CORS_ORIGINS` (comma-separated allowed origins; stateless `GET`/`OPTIONS` only)
- `MIN_STOP_ZOOM` (`13`), `MAX_VIEWPORT_STOPS` (`150`)
- `STRIDE_API_BASE_URL`, `STRIDE_TIMEOUT_SECONDS` (`3.0`)
- `GEOCODING_ENABLED` (`true`), `GEOCODING_BASE_URL` (`https://photon.komoot.io/api/`), `GEOCODING_TIMEOUT_SECONDS` (`2.0`)

---

## Dual Data Mode (`Static` / `Live`)

Toggle between **Static** and **Live** directly in the floating header:
- `mode=static` → queries local SQLite (`data_source: "static"`).
- `mode=live` → queries Open Bus Stride API via `httpx` with `STRIDE_TIMEOUT_SECONDS` (`data_source: "live"`).
- On timeout, HTTP error, empty feed, or malformed JSON, `ProviderManager` automatically falls back to `StaticSQLiteProvider` and returns `data_source: "fallback"` with a structured `fallback_reason` (`live_api_timeout`, `live_api_error`, `no_live_data`, `live_parse_error`, `live_provider_not_configured`), rendered as an amber warning badge in the UI.

---

## REST API Summary

| Method & Path | Purpose |
| --- | --- |
| `GET /api/health` | API liveness, SQLite connection state (`connected` / `not_initialized` / `error`), and stop count |
| `GET /api/config` | Safe runtime defaults (`default_lang`, `default_data_mode`, zoom/cap, default center) |
| `GET /api/stops` | Viewport-filtered stops (`min_lat`, `max_lat`, `min_lon`, `max_lon`, `zoom`, `limit <= 150`) |
| `GET /api/search` | Bilingual stops, lines, and geocoded places/addresses (`q`, `limit`) |
| `GET /api/routes/{route_id}` | Route metadata, ordered stops per direction, and shape polyline (with stop fallback) |
| `GET /api/stops/{stop_id}/arrivals` | Upcoming arrivals (`mode=static\|live`, optional `at`, `limit`) with fallback metadata |
| `GET /api/plan` | Ranked 0/1-transfer itineraries for stops or place coords with `900m` nearby-walk comparison, clipped GTFS `polyline`, and `LegStop` lists |

---

## Automated Testing & Production Build

```powershell
# Backend (pytest unit + integration tests)
cd backend
.\.venv\Scripts\pytest -v

# Frontend (Vitest + React Testing Library)
cd frontend
npm test

# Frontend production build (uses frontend/.env.production -> VITE_DEFAULT_LANG=en)
cd frontend
npm run build
```

---

## Course Compliance (Agentic Software Engineering, Modules 4–7)

- **7-Part Agentic Workflow (Module 4):** Every feature followed `Intent → Specification → Context → Plan → Execution → Verification → Audit Trail`.
- **ADE Memory & Audit Trail (Module 5):** `AGENT.md`, `PLAN.md` (14 days / 28 atomic Conventional Commits), and `CONTEXT.md` (running session log) maintain cross-session continuity.
- **Spec-Driven Development (Module 6):** `openspec/project.md` holds the 4 framing deliverables (Problem Statement, Stakeholders, Checkable Definition of Done, Out-of-Scope) and explicit assumptions (`A1–A8`), co-evolving alongside `openspec/specs/*.md`.
- **Web Trust Boundaries (Module 7):** Untrusted browser client, authoritative FastAPI server (validation, routing, CORS, external API calls, env config), indexed SQLite persistence, and zero committed secrets or raw DB/GTFS binaries.
