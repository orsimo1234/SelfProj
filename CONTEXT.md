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
