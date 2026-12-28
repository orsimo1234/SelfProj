# Proposal: 001-mvp-foundation — Moovit Lite MVP

## Why
Build a fast, clutter-free public transit web application for the Holon / Rishon LeZion / Tel Aviv corridor that demonstrates disciplined Agentic Software Engineering (Course Modules 4–7): explicit upstream framing, spec-driven development, clear client/server/database trust boundaries, dual-mode data resilience, viewport-optimized mapping, bilingual RTL/LTR support, and automated test verification.

## What Changes
1. **Documentation & OpenSpec Foundation:** `AGENT.md`, `PLAN.md`, `CONTEXT.md`, and `openspec/` specs.
2. **Data Layer:** Local SQLite schema with spatial/schedule indexes, deterministic seed script (`seed_db.py`), and standalone Israeli MoT GTFS trimmer (`trim_gtfs.py`).
3. **Backend Service (FastAPI):** Strategy-pattern data providers (`StaticSQLiteProvider` + `LiveStrideProvider` with graceful fallback), viewport-filtered stops endpoint, bilingual search + universal geocoding (`geocoding.py`: landmarks, Photon, Nominatim), route polylines, arrivals board (handling `>= 24:00:00` and weekday/weekend calendars), and batched multi-stop 0/1-transfer A-to-B planner with `900m` nearby-stop + walking comparisons and clipped GTFS road geometry.
4. **Frontend App (React + Vite + Tailwind + Leaflet):** Mobile-first floating search (in-flow dropdown), debounced viewport markers, one-shot browser geolocation (`useUserLocation`), responsive bottom sheet / side panel (`ResponsivePanel`), road-accurate journey overlays with expandable stop timelines, favorites & recent history, runtime Static/Live mode toggle with status badge, and instant HE (RTL) / EN (LTR) switching governed by `DEFAULT_LANG`.
5. **Verification & Docs:** `pytest` backend suite, `Vitest` frontend suite, and complete `README.md`.
