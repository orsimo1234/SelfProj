# PLAN.md — Moovit Lite 2-Week Development Roadmap

> **Workflow Rule:** 14 Days · 6 Phases · 2 Focused Commits per Day (28 Commits Total).
> Work strictly day-by-day and commit-by-commit. Do not combine multiple days into one commit.
> At the end of each step, check off `[x]`, update the relevant `openspec/` files, and append a session log entry to `CONTEXT.md`.

---

## Phase 1: Project Initialization, Environment Setup, OpenSpec & Core Docs (Days 1–2)

### Day 1 — Core Documentation, OpenSpec & Repo Skeleton
- [x] **Commit 1:** Create `AGENT.md`, `openspec/` (`project.md`, 4 specs, `001-mvp-foundation/`), `PLAN.md`, and initial `CONTEXT.md` before writing application code.
  - **Commit Message:** `chore(docs): initialize AGENT.md, PLAN.md, CONTEXT.md, and OpenSpec structure`
- [ ] **Commit 2:** Initialize Git repository, `.gitignore` (protecting `.env`, `*.db`, GTFS zips), root/service `.env.example` (`DEFAULT_LANG=he`), FastAPI `backend/` skeleton (`/api/health`, `/api/config`), and React + Vite + Tailwind `frontend/` skeleton.
  - **Commit Message:** `chore(setup): initialize git, env templates, and backend/frontend skeletons`

### Day 2 — SQLite Schema, Seed Data & GTFS Trimmer
- [ ] **Commit 3:** Implement `backend/app/db.py` with normalized SQLite schema (`stops`, `routes`, `calendar`, `trips`, `stop_times`, `shapes`) and performance indexes (`idx_stops_lat_lon`, `idx_stop_times_stop_dep`, `idx_trips_route`), plus GTFS time parser (`>= 24:00:00`).
  - **Commit Message:** `feat(db): create SQLite schema with spatial/schedule indexes and GTFS time helpers`
- [ ] **Commit 4:** Implement deterministic `backend/scripts/seed_db.py` (bilingual Holon/Rishon LeZion/Tel Aviv dataset with after-midnight & weekend trips) and standalone `backend/scripts/trim_gtfs.py` for Israeli MoT GTFS (`data.gov.il`).
  - **Commit Message:** `feat(gtfs): add seed dataset loader and standalone Israeli MoT GTFS trimmer`

---

## Phase 2: Backend Development — APIs, Static Provider & Routing Engine (Days 3–5)

### Day 3 — Strategy Base, Viewport Stops & Search
- [ ] **Commit 5:** Define Pydantic domain/response models (`backend/app/models/`) and `TransitDataProvider` Strategy interface + `ProviderManager` (`backend/app/providers/base.py`, `manager.py`).
  - **Commit Message:** `feat(api): add Pydantic schemas and TransitDataProvider strategy interface`
- [ ] **Commit 6:** Implement `GET /api/stops` (strict bounding box `min_lat`/`max_lat`/`min_lon`/`max_lon`, `zoom >= 13` guard, `limit <= 150` cap) and `GET /api/search` (stops & routes by name/code/number).
  - **Commit Message:** `feat(api): implement viewport-filtered stops endpoint and transit search`

### Day 4 — Route Polylines & Static Scheduled Arrivals
- [ ] **Commit 7:** Implement `GET /api/routes/{route_id}` returning route metadata, ordered stops by direction, and polyline coordinates from `shapes` (with stop-sequence fallback).
  - **Commit Message:** `feat(api): implement route detail and polyline geometry endpoint`
- [ ] **Commit 8:** Implement `StaticSQLiteProvider` and `GET /api/stops/{stop_id}/arrivals` handling active weekday/weekend `calendar` rules and after-midnight (`00:00–03:59` querying previous day's `>= 24:00:00` trips).
  - **Commit Message:** `feat(arrivals): implement StaticSQLiteProvider with calendar and after-midnight support`

### Day 5 — A-to-B Routing Engine (0 & 1 Transfer)
- [ ] **Commit 9:** Implement 0-transfer (direct trip) A-to-B route search service and expose `GET /api/plan` with input validation and deterministic ranking.
  - **Commit Message:** `feat(routing): implement 0-transfer direct trip planner and /api/plan endpoint`
- [ ] **Commit 10:** Extend routing engine to 1-transfer BFS/Dijkstra supporting same-stop transfers and nearby walking transfers (up to 400m Haversine + 2 min buffer).
  - **Commit Message:** `feat(routing): add 1-transfer BFS/Dijkstra routing with walking transfer support`

---

## Phase 3: UI / Frontend Development — Map, Search, Arrivals & Planner (Days 6–8)

### Day 6 — Mobile-First Shell & Viewport-Optimized Map
- [ ] **Commit 11:** Build responsive mobile-first app shell (`100dvh` map canvas, floating header container, bottom sheet / desktop side panel skeleton) with Tailwind CSS and Leaflet + OpenStreetMap tiles.
  - **Commit Message:** `feat(ui): build mobile-first Leaflet OpenStreetMap shell and responsive panel`
- [ ] **Commit 12:** Implement `useViewportStops` hook with `300ms` debounce, `AbortController` cancellation, `min_stop_zoom` zoom prompt, and interactive stop markers.
  - **Commit Message:** `feat(map): add debounced viewport stop loading with marker cap and zoom guard`

### Day 7 — Search, Stop Arrivals Board & Route Polylines
- [ ] **Commit 13:** Implement floating `SearchBar` (debounced `/api/search` lookup for stops and lines) that pans/zooms map and opens selected stop or route.
  - **Commit Message:** `feat(ui): implement floating search bar for stops and transit lines`
- [ ] **Commit 14:** Implement `ArrivalsBoard` ("Arriving in X min") inside the bottom sheet/side panel and render selected line's `<Polyline>` on the Leaflet map.
  - **Commit Message:** `feat(ui): add stop arrivals board and map route polyline overlay`

### Day 8 — A-to-B Planner UI & Local Persistence
- [ ] **Commit 15:** Implement `RoutePlanner` view (origin/destination pickers, swap button, departure time selector, 0/1-transfer itinerary cards with walk & transit legs).
  - **Commit Message:** `feat(ui): build A-to-B route planner view for 0 and 1 transfer trips`
- [ ] **Commit 16:** Implement `localStorage` persistence for Favorite Stops (star/unstar) and Recent Search History (deduplicated, capped at 8) with quick-access list.
  - **Commit Message:** `feat(ui): persist favorite stops and recent search history in localStorage`

---

## Phase 4: Integration — Dual-Mode Live API, Fallback & Bilingual i18n (Days 9–10)

### Day 9 — Live Open Bus Stride Provider & Runtime Toggle
- [ ] **Commit 17:** Implement `LiveStrideProvider` (`httpx` async client with 3s timeout) querying Open Bus Stride API and automatic graceful fallback to `StaticSQLiteProvider` in `ProviderManager`.
  - **Commit Message:** `feat(live): implement LiveStrideProvider with timeout and static fallback`
- [ ] **Commit 18:** Add runtime `ModeToggle` (`Static` / `Live`) in the frontend header, pass `mode` query param to `/arrivals`, and display live/static/fallback status badge.
  - **Commit Message:** `feat(ui): add runtime Static/Live mode toggle and fallback status badge`

### Day 10 — Bilingual i18n (Hebrew RTL / English LTR) & Full Integration
- [ ] **Commit 19:** Implement `I18nContext` (`src/i18n/he.json`, `en.json`), instant language toggle button (`עב` / `EN`), `DEFAULT_LANG` / `VITE_DEFAULT_LANG` initialization, and RTL-safe Tailwind logical classes.
  - **Commit Message:** `feat(i18n): add Hebrew RTL and English LTR translations with DEFAULT_LANG config`
- [ ] **Commit 20:** Complete frontend-backend state integration: unified API error banners, loading skeletons, localized stop/route name rendering, and smooth map-to-sheet synchronization.
  - **Commit Message:** `feat(integration): wire end-to-end loading, error handling, and localized data rendering`

---

## Phase 5: Testing & Quality Assurance — pytest, Vitest & Bug Fixes (Days 11–12)

### Day 11 — Backend Automated Testing (`pytest`)
- [ ] **Commit 21:** Add `pytest` unit tests for GTFS time parsing (`>= 24:00:00`), weekday/weekend calendar filtering, `seed_db.py`, and `trim_gtfs.py` corridor bounding-box filtering.
  - **Commit Message:** `test(backend): add pytest unit tests for GTFS parsing, calendars, and trimmer`
- [ ] **Commit 22:** Add `pytest` integration tests for FastAPI endpoints (`/stops` viewport cap & zoom guard, `/search`, `/arrivals` after-midnight, `/plan` 0/1-transfer, and Live-to-Static fallback via mocked `httpx`).
  - **Commit Message:** `test(backend): add pytest integration tests for API endpoints and live fallback`

### Day 12 — Frontend Automated Testing (`Vitest`) & QA Polish
- [ ] **Commit 23:** Add `Vitest` + React Testing Library tests for `SearchBar`, `ArrivalsBoard`, `ModeToggle` (fallback badge), `RoutePlanner`, and RTL/LTR direction switching.
  - **Commit Message:** `test(frontend): add Vitest component tests for search, arrivals, mode toggle, and i18n`
- [ ] **Commit 24:** Resolve any defects uncovered during QA, refine mobile bottom-sheet ergonomics, verify WCAG AA contrast, and confirm clean RTL mirroring across all views.
  - **Commit Message:** `fix(qa): polish RTL layout mirroring, contrast, and responsive sheet behavior`

---

## Phase 6: Final Polish & Documentation (Days 13–14)

### Day 13 — Production Config, Security Audit & OpenSpec Sync
- [ ] **Commit 25:** Add production environment config (`DEFAULT_LANG=en`, `VITE_DEFAULT_LANG=en` vs dev `he`), audit `.env.example`, CORS settings, input validation, and verify zero secrets/DB files are tracked by Git.
  - **Commit Message:** `chore(config): finalize dev/prod DEFAULT_LANG configs and security audit`
- [ ] **Commit 26:** Synchronize all `openspec/` specifications (`project.md`, `specs/*.md`, `001-mvp-foundation/*`) and `AGENT.md` with the final implemented system.
  - **Commit Message:** `docs(openspec): synchronize specifications and framing with final implementation`

### Day 14 — Final `README.md` & Course Verification
- [ ] **Commit 27:** Write comprehensive `README.md` covering project vision, architecture & request cycle, tech stack, setup & run steps (seed vs Israeli MoT GTFS trimmer), Dual Mode, `DEFAULT_LANG` config, and testing commands.
  - **Commit Message:** `docs(readme): write complete setup, architecture, and course guide README`
- [ ] **Commit 28:** Run full end-to-end verification (`pytest`, `Vitest`, `npm run build`, live server smoke check), check off all remaining items in `PLAN.md` & `openspec/`, and write final `CONTEXT.md` session summary.
  - **Commit Message:** `chore(release): verify full test suite, production build, and finalize CONTEXT.md`
