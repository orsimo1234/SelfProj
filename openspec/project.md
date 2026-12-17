# OpenSpec Project Framing — Moovit Lite

> **Course Note (Module 6 — "Written in Pencil"):**
> This document is the living upstream framing for **Moovit Lite**. Each of the four deliverables below and the explicit assumptions list are written to be inspectable, testable, and revised whenever implementation teaches us something new.

---

## 1. Project Overview & Tech Context

- **Name:** Moovit Lite
- **Purpose:** A fast, clutter-free public transit web application for searching stops/lines, checking upcoming arrivals (static schedule or live API with safe fallback), viewing stops on an interactive map, and planning 0- or 1-transfer trips.
- **Tech Stack:**
  - **Backend:** Python 3.11+ / FastAPI, Pydantic, `sqlite3`, `httpx`
  - **Database:** Local SQLite file (`backend/data/moovit_lite.db`)
  - **Frontend:** React (Vite), Tailwind CSS, Leaflet + OpenStreetMap
  - **Testing:** `pytest` (backend), `Vitest` + React Testing Library (frontend)
  - **i18n:** Hebrew (`he`, RTL — local dev default) and English (`en`, LTR — production default) via `DEFAULT_LANG`

---

## 2. The Four Framing Deliverables (Course Module 6)

### 2.1 Problem Statement
*Focuses on the situation that needs to change—not a single pre-baked UI implementation:*

Urban public transit riders in the Holon / Rishon LeZion / Tel Aviv corridor often abandon or struggle with existing transit apps because interfaces are cluttered with ads, slow to load stops on the map, hide whether arrival times are scheduled or live, and make simple bilingual (Hebrew/English) stop checks and 0–1 transfer trip planning unnecessarily complex.

### 2.2 Stakeholder List
*Everyone who uses, maintains, approves, or is relied upon by the system:*

1. **Daily Commuters & Occasional Riders (HE & EN):** Need fast stop lookup, trustworthy arrival countdowns, clear live-vs-scheduled status, and simple A-to-B trip options on mobile or desktop.
2. **Developer / Course Student:** Builds, tests, documents, and presents the application following strict Vibe Coding / Agentic Software Engineering discipline.
3. **Course Instructor / Evaluator:** Reviews `AGENT.md`, `OpenSpec`, `PLAN.md`, `CONTEXT.md`, Git commit granularity, test coverage, and architectural boundaries.
4. **Israeli Ministry of Transport GTFS (`data.gov.il`):** Upstream source of static transit schedules, stops, routes, shapes, and calendars; schema or feed changes affect `trim_gtfs.py`.
5. **Open Bus Stride API:** Upstream live bus arrival feed; subject to latency, rate limits, or downtime (mitigated by timeout + automatic Static Mode fallback).
6. **OpenStreetMap Tile Service:** Upstream map tile provider for Leaflet; subject to fair-use tile policies (no paid API keys required).

### 2.3 Definition of Done (Checkable Criteria)
*Objective statements two people reading the result cannot disagree on:*

1. **Zero-Config Local Boot:** Running `seed_db.py` creates `backend/data/moovit_lite.db` so the FastAPI backend and React frontend start and work end-to-end without requiring the full nationwide GTFS zip.
2. **GTFS Trimmer Script:** Running `trim_gtfs.py` against an Israeli MoT GTFS zip/directory filters stops, routes, trips, stop_times, calendar, and shapes down to the configured local corridor bounding box into SQLite.
3. **Viewport-Optimized Map:** Panning/zooming the Leaflet map triggers a debounced `GET /api/stops` request with bounding box (`min_lat`, `max_lat`, `min_lon`, `max_lon`) and `zoom`, executes against indexed SQLite `stop_lat`/`stop_lon`, and returns at most `limit` (default `150`) stops (or empty list below `MIN_STOP_ZOOM`).
4. **Search & Line Polyline:** Searching by stop name, stop code, or route number returns matching stops/lines; selecting a line displays its route polyline on the map.
5. **Arrivals Board Edge Cases:** Selecting any stop displays upcoming arrivals ("Arriving in X min"), accurately sorting after-midnight GTFS times (`>= 24:00:00`) and filtering trips by active weekday/weekend service calendars.
6. **A-to-B Routing (0 or 1 Transfer):** Given origin stop, destination stop, and departure time, `/api/plan` returns valid 0-transfer (direct) and 1-transfer itineraries (via shared stop or nearby walking transfer) sorted by arrival time.
7. **Dual Data Mode & Graceful Fallback:** Switching between Static and Live modes in the UI changes the active data provider at runtime; when Live Mode fails or times out, the backend automatically returns Static Mode results with `data_source: "fallback"` and the UI displays a clear fallback badge.
8. **Bilingual RTL/LTR & `DEFAULT_LANG`:** Setting `DEFAULT_LANG=he` boots in Hebrew (`dir="rtl"`), `DEFAULT_LANG=en` boots in English (`dir="ltr"`), and the header toggle switches language and layout direction immediately without reload.
9. **Favorites & Recent History:** Users can save/remove favorite stops and revisit recent searches, persisted across page reloads.
10. **Automated Verification:** `pytest` (backend unit + integration tests) and `Vitest` (frontend unit/component tests) run and pass with zero skipped assertions on core flows.

### 2.4 Out-of-Scope List
*Features a reasonable person might expect that we deliberately exclude:*

1. User authentication, accounts, cloud profile sync, or backend-stored personal favorites.
2. Mobile ticket purchasing, Rav-Kav integration, or payment flows.
3. Turn-by-turn live GPS navigation or background location tracking.
4. Native iOS/Android apps (web-first responsive PWA-style UI only).
5. Crowdsourced rider alerts, driver chat, or social features.
6. Multi-transfer (`>= 2` transfers) or multi-modal (bike-share/scooter/taxi) routing.
7. Committing raw nationwide Israeli GTFS archives (hundreds of MB) into the Git repository.

---

## 3. Explicit Assumptions List (Module 6 — Silences Made Explicit)

To avoid hidden assumptions during implementation, the following defaults are adopted and open to user override before Day 1 coding:

| # | Area | Explicit Assumption | Override / Notes |
| --- | --- | --- | --- |
| A1 | **Default Corridor Bounding Box** | Holon / Rishon LeZion / Tel Aviv corridor: `lat` `[31.94, 32.12]`, `lon` `[34.73, 34.86]`, centered near `[32.025, 34.785]` (Holon/Tel Aviv border) | Configurable via `.env` / script CLI args |
| A2 | **Viewport Marker Cap & Zoom** | `MIN_STOP_ZOOM = 13`, `MAX_VIEWPORT_STOPS = 150`, frontend map move/zoom debounce = `300ms` | Prevents browser clutter and slow renders |
| A3 | **Database Driver** | Python stdlib `sqlite3` (no heavy ORM needed) with explicit SQL schema & parameterized queries | Fast, zero extra DB dependencies, transparent SQL |
| A4 | **1-Transfer Walking Radius** | Up to `400m` (Haversine) at `1.2 m/s` (~80 m/min) plus `2 min` minimum transfer buffer | Allows realistic nearby-stop transfers as well as same-stop transfers |
| A5 | **Live API (Open Bus Stride)** | Query Stride SIRI stop-monitoring / vehicle-locations endpoints via `httpx` with `3.0s` timeout; map Stride line/stop identifiers to local GTFS `stop_code`/`route_short_name` and fall back to Static SQLite on any timeout/HTTP/parse error | Ensures app never crashes or hangs if external API is slow/down |
| A6 | **Client Persistence** | Favorites and recent search history stored in browser `localStorage` under versioned keys (`moovit_lite_favorites_v1`, `moovit_lite_recents_v1`) | Keeps backend stateless and avoids user auth |
| A7 | **Frontend Styling & Icons** | React + Vite (JSX) + Tailwind CSS v3/v4 + `lucide-react` icons + `leaflet` | Clean, lightweight, zero paid API keys |
| A8 | **Bilingual Data Display** | UI chrome is fully translated (`he` / `en`). Seed dataset includes both Hebrew and English stop/route names; real GTFS stops fall back gracefully to their primary GTFS `stop_name` when no secondary translation exists | Realistic for Israeli MoT GTFS feeds |
