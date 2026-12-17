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
