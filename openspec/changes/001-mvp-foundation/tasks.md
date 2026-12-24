# Tasks: 001-mvp-foundation

Mirrors the 6 phases in `PLAN.md`. Updated alongside `PLAN.md` and `CONTEXT.md` at the end of every session.

## Phase 1: Project Initialization, Environment Setup, OpenSpec & Core Docs
- [x] Create `AGENT.md`, `openspec/` structure, `PLAN.md`, and `CONTEXT.md`
- [x] Initialize Git, `.gitignore`, `.env.example`, and backend/frontend skeletons
- [x] Implement SQLite schema, indexes, and `db.py`
- [x] Implement `seed_db.py` and standalone `trim_gtfs.py`

## Phase 2: Backend Development
- [ ] Define Pydantic schemas and `TransitDataProvider` Strategy base
- [ ] Implement `GET /api/stops` (viewport bbox + zoom cap) and `GET /api/search`
- [ ] Implement `GET /api/routes/{route_id}` (polyline + ordered stops)
- [ ] Implement `StaticSQLiteProvider` arrivals (after-midnight `>= 24:00:00` + calendars)
- [ ] Implement 0-transfer routing service and `/api/plan` endpoint
- [ ] Extend routing engine to 1-transfer BFS/Dijkstra (same-stop & 400m walk)

## Phase 3: UI / Frontend Development
- [ ] Initialize mobile-first React + Tailwind + Leaflet + OSM shell
- [ ] Implement debounced viewport stop loading & marker cap
- [ ] Implement floating search bar & responsive bottom sheet / side panel
- [ ] Implement arrivals board & route polyline rendering
- [ ] Implement A-to-B route planner UI
- [ ] Implement persisted favorites & recent search history

## Phase 4: Integration (Dual-Mode Live API & Bilingual i18n)
- [ ] Implement `LiveStrideProvider` + timeout + automatic Static fallback
- [ ] Implement runtime Static/Live mode toggle & status/fallback badge
- [ ] Implement Hebrew (RTL) / English (LTR) i18n + `DEFAULT_LANG` config
- [ ] Wire unified error states, loading skeletons, and full end-to-end integration

## Phase 5: Testing & Quality Assurance
- [ ] Write backend `pytest` unit tests (GTFS parsing, after-midnight, 0/1-transfer routing)
- [ ] Write backend `pytest` integration tests (FastAPI endpoints, viewport limits, Live fallback)
- [ ] Write frontend `Vitest` tests (search, arrivals, mode toggle, RTL/LTR switching)
- [ ] Fix QA bugs and polish RTL mirroring, accessibility contrast & responsiveness

## Phase 6: Final Polish & Documentation
- [ ] Audit `.env` / `DEFAULT_LANG` (dev `he` vs prod `en`), CORS & security boundaries
- [ ] Sync all `openspec/` specs and `PLAN.md` with final implementation
- [ ] Write comprehensive `README.md` (setup, GTFS script, run, architecture, course compliance)
- [ ] Run final full verification (`pytest`, `Vitest`, build, smoke check) and finalize `CONTEXT.md`
