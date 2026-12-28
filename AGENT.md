# AGENT.md — Moovit Lite Engineering & Agent Instructions

> **MANDATORY SESSION-START RULE**
> At the beginning of EVERY session—before reading source code, planning edits, or running commands—you MUST read:
> 1. `AGENT.md` (this file)
> 2. `PLAN.md` (current 14-day roadmap & checkboxes)
> 3. `CONTEXT.md` (session history & pending next steps)
> 4. Active OpenSpec files: `openspec/project.md`, relevant files in `openspec/specs/`, and `openspec/changes/001-mvp-foundation/`
>
> Never skip this step. Without reading the memory and spec files, an agent starts every session empty (Course Module 5).

---

## 1. Project Overview & Goal

- **Project Name:** Moovit Lite
- **Goal:** Build a clean, modern, fast public transit web application inspired by Moovit—with a sharper, clutter-free UI and disciplined agentic software engineering architecture.
- **Primary Corridor (Local Static Dataset):** Holon / Rishon LeZion / Tel Aviv corridor (Israeli Ministry of Transport GTFS + deterministic seed dataset).
- **Core Capabilities:**
  - Viewport-optimized Leaflet + OpenStreetMap stop map (bounding box + zoom threshold + debounced queries + marker cap).
  - Search stops and bus/transit lines by name or number.
  - Stop arrivals board ("Arriving in X min") supporting after-midnight trips (`>= 24:00:00`) and weekday/weekend calendars.
  - A-to-B route planner supporting 0 or 1 transfer (BFS/Dijkstra over the local transit graph).
  - Dual Data Mode via Strategy pattern: **Static / Local SQLite Mode** (default in Phase 1) and **Live API Mode** (Open Bus Stride API) with automatic, graceful fallback to Static Mode and a visible UI status badge.
  - Bilingual UI: Hebrew (`he`, RTL) and English (`en`, LTR), switchable instantly at runtime, governed by `DEFAULT_LANG` (`he` in local dev, `en` in production).
  - Persistent favorites and recent search history (`localStorage`).

---

## 2. Tech Stack

| Layer | Technology | Notes |
| --- | --- | --- |
| **Backend** | Python 3.11+, FastAPI, Pydantic, Uvicorn | Authoritative server layer; holds config, validation, routing, and external API calls |
| **Database** | SQLite (single local file: `backend/data/moovit_lite.db`) | No MongoDB, no external DB APIs; indexed on `(stop_lat, stop_lon)` and `stop_times` |
| **Live Data** | Open Bus Stride API (`httpx` async client) | Timeout-bounded with automatic fallback to `StaticSQLiteProvider` |
| **Static Data** | Israeli MoT GTFS (`data.gov.il`) + `trim_gtfs.py` + `seed_db.py` | Standalone trimmer script + small deterministic seed dataset for instant dev/testing |
| **Frontend** | React (Vite), Tailwind CSS, Leaflet + OpenStreetMap | No paid map keys; mobile-first floating search, bottom sheet / desktop side panel |
| **Testing** | `pytest` (backend) + `Vitest` & Testing Library (frontend) | Unit + integration tests; verified against OpenSpec before claiming completion |

---

## 3. Planned Folder Structure

```text
SelfProj/
├── AGENT.md                          # Project rules, architecture & conventions (this file)
├── PLAN.md                           # 14-day (28-commit) phased execution roadmap
├── CONTEXT.md                        # Running session log & decision memory
├── README.md                         # Final setup, run instructions & architecture guide (Phase 6)
├── .gitignore                        # Excludes .env, *.db, GTFS zips, node_modules, .venv
├── .env.example                      # Safe local dev environment template (DEFAULT_LANG=he)
├── .env.production.example           # Safe production environment template (DEFAULT_LANG=en)
├── openspec/                         # Spec-Driven Development (Source of Truth)
│   ├── project.md                    # Framing (4 deliverables), tech context & assumptions
│   ├── specs/
│   │   ├── data-ingestion.md         # SQLite schema, indexes, trim_gtfs.py & seed_db.py
│   │   ├── transit-api.md            # Strategy pattern, REST API contract & fallback metadata
│   │   ├── routing-engine.md         # 0/1-transfer BFS/Dijkstra, nearby-walk & GTFS clipping
│   │   └── frontend-ui.md            # Map viewport, bottom sheet, geolocation, dual-mode, i18n
│   └── changes/
│       └── 001-mvp-foundation/
│           ├── proposal.md           # MVP scope & rationale
│           ├── design.md             # Architecture, request cycle & Strategy trade-offs
│           └── tasks.md              # Phase-level OpenSpec task tracker
├── backend/
│   ├── .env.example
│   ├── .env.production.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI entrypoint, CORS, routers
│   │   ├── config.py                 # Pydantic settings (env-aware DEFAULT_LANG, DB_PATH, timeouts)
│   │   ├── db.py                     # SQLite connection helper & schema initialization
│   │   ├── models/                   # Pydantic request/response schemas (incl. LegStop, PlaceResult)
│   │   ├── providers/                # Strategy pattern: base, static_sqlite, live_stride, manager
│   │   ├── services/                 # transit_queries, geocoding (Photon/Nominatim), routing
│   │   └── routers/                  # FastAPI route handlers (/health, /config, /stops, /search, /routes, /plan)
│   ├── scripts/
│   │   ├── trim_gtfs.py              # Standalone Israeli MoT GTFS corridor trimmer -> SQLite
│   │   └── seed_db.py                # Deterministic 15-stop bilingual seed dataset loader
│   ├── data/                         # Local SQLite DB (gitignored)
│   └── tests/                        # pytest unit & integration suites
└── frontend/
    ├── .env.example
    ├── .env.production               # Safe Vite production defaults (VITE_DEFAULT_LANG=en)
    ├── package.json
    ├── vite.config.js                # Vite + Vitest config
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── config.js                 # Reads VITE_DEFAULT_LANG & API base URL
        ├── i18n/                     # he.json, en.json, I18nContext (RTL/LTR dir toggling)
        ├── services/                 # api.js (abort/fetch helpers & localization)
        ├── hooks/                    # useViewportStops, useUserLocation, useDebounce, useLocalStorage
        ├── components/               # MapCanvas, FloatingHeader, SearchBar, ResponsivePanel, ArrivalsBoard, RouteDetailView, RoutePlanner, ModeToggle, FavoritesAndRecents, ErrorBanner, LoadingSkeleton
        └── __tests__/                # Vitest unit & component tests
```

---

## 4. Course Methodology & Architectural Guidelines

Strictly follow the principles from **Agentic Software Engineering (Modules 4–7)**:

1. **The 7-Part Agentic Workflow (Module 4):**
   Every task runs as a complete spiral:
   `Intent → Specification → Context → Plan → Execution → Verification → Audit Trail`.
   - Never jump straight to execution without checking the OpenSpec specification.
   - Never skip verification (`pytest`, `Vitest`, or explicit acceptance checks against the spec).
   - Always close the loop with the Audit Trail (`PLAN.md`, `openspec/`, `CONTEXT.md`, and Git commit).

2. **Framing & Spec Co-Evolution (Module 6):**
   - `openspec/` is the **single source of truth**. If implementation discovers a missing edge case or better boundary, update the relevant `openspec/` file in the same session.
   - Keep the 4 framing deliverables in `openspec/project.md` (Problem Statement, Stakeholder List, Definition of Done, Out-of-Scope List) current.

3. **ADE Minimal-Footprint & Independent Verification (Module 5):**
   - Keep each commit focused on the current `PLAN.md` step. Do not combine multiple days or refactor unrelated code.
   - Verify behavior with real tests and tool output—never assume code works without running checks.

4. **Web App Architecture & Trust Boundaries (Module 7):**
   - **Browser (Frontend) is untrusted:** Never store API keys, private config, or authoritative transit/routing logic in the browser.
   - **Backend holds authority:** FastAPI owns input validation (Pydantic), `.env` config, Stride API calls, fallback decisions, and routing calculations.
   - **Database holds persistent state:** SQLite stores normalized GTFS entities with explicit indexes for fast viewport and schedule queries.
   - **Request Cycle Anchor:** Every feature must map clearly onto:
     `Browser → HTTP Request → FastAPI Router → Provider/Service → SQLite / Stride API → JSON Response → UI Render`.

5. **Design Patterns & Key Engineering Rules:**
   - **Strategy Pattern for Data Mode:** Define an abstract `TransitDataProvider` interface. `StaticSQLiteProvider` and `LiveStrideProvider` both return normalized domain models. A provider coordinator executes `LiveStrideProvider` when `mode=live` and catches timeouts/errors to fall back transparently to `StaticSQLiteProvider`, attaching `data_source` (`"static"`, `"live"`, or `"fallback"`) and optional `fallback_reason`.
   - **Map Viewport Optimization:** Never expose or call an endpoint that dumps all stops. `GET /api/stops` requires `min_lat`, `max_lat`, `min_lon`, `max_lon`, checks `zoom >= MIN_STOP_ZOOM`, queries SQLite using `idx_stops_lat_lon`, and caps results (`limit <= 150`). Frontend debounces `moveend`/`zoomend` (~300ms) and cancels stale requests.
   - **Bilingual RTL/LTR First:** Use Tailwind logical properties (`ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`, `text-start`) rather than `ml-*`/`mr-*`/`left-*`/`right-*` so layouts mirror cleanly between Hebrew (`dir="rtl"`) and English (`dir="ltr"`).

---

## 5. Coding Conventions & Naming Rules

- **Python (Backend):**
  - Follow PEP 8, 4-space indentation, explicit type hints on all functions and Pydantic models.
  - Naming: `snake_case` for files, functions, variables; `PascalCase` for classes; `UPPER_SNAKE_CASE` for constants.
  - Always use parameterized SQL queries (`?` placeholders)—never interpolate strings into SQL.
  - Keep functions single-purpose with early returns and concise docstrings.
- **JavaScript / React (Frontend):**
  - Functional components and hooks only.
  - Naming: `PascalCase` for components (`MapCanvas.jsx`), `camelCase` with `use` prefix for hooks (`useViewportStops.js`), `snake_case` or `camelCase` consistently for utilities.
  - All user-visible strings must go through the i18n translation dictionary (`he.json` / `en.json`)—no hardcoded UI copy in components.
- **Comments & Docs:**
  - Comment *why* (non-obvious GTFS >24:00 rules, fallback thresholds, RTL workarounds), not *what*.

---

## 6. Security & Environment Guidelines

- **Secrets & `.env`:**
  - Never commit `.env` files, private keys, tokens, or `backend/data/*.db` / raw GTFS `.zip` files.
  - Provide `.env.example` in root (or `backend/.env.example` and `frontend/.env.example`) documenting every variable with safe defaults.
- **Environment Config (`DEFAULT_LANG`):**
  - Local development defaults to `DEFAULT_LANG=he` (Hebrew, RTL).
  - Production environment configuration sets `DEFAULT_LANG=en` (English, LTR).
  - Expose active server defaults safely via `GET /api/config` (never expose secrets).
- **Input Validation & CORS:**
  - Validate bounding boxes (`min_lat < max_lat`, valid coordinate ranges), search query length, and time parameters via Pydantic.
  - Restrict CORS origins via environment configuration (`CORS_ORIGINS`).

---

## 7. Git Workflow & Commit Conventions

- Follow `PLAN.md` strictly: **1 day = 2 focused commits** (~28 commits total). Do not batch multiple days into one commit.
- Use **Conventional Commits**:
  - `chore(scope): ...` — docs, setup, tooling, config
  - `feat(scope): ...` — new backend or frontend capability
  - `fix(scope): ...` — bug fix
  - `test(scope): ...` — pytest or Vitest additions/updates
  - `docs(scope): ...` — README, OpenSpec, or documentation updates
  - `refactor(scope): ...` — internal cleanup with no behavior change

---

## 8. End-of-Session Protocol (Mandatory)

At the end of EVERY session or completed task:
1. **Update `PLAN.md`:** Check off (`[x]`) only the completed items verified in this session.
2. **Update `openspec/`:** Synchronize any changed specs, design notes, or `openspec/changes/001-mvp-foundation/tasks.md`.
3. **Append to `CONTEXT.md`:** Add a new dated session entry with summary, decisions, modified files, completed `PLAN.md` items, and next steps.
4. **Remind the User:** Output the exact suggested `git commit` message from `PLAN.md` for that step.
