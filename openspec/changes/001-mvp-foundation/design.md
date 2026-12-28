# Design: 001-mvp-foundation — Moovit Lite Architecture

## 1. Request Cycle Anchor (Course Module 7)

Every user action maps explicitly across the four architectural layers:

```text
[Browser: React + Leaflet (Untrusted)]
    │  HTTP / JSON (AbortController + 300ms debounce)
    ▼
[Backend: FastAPI Routers & Pydantic Validation (Authoritative)]
    │  Strategy Pattern (ProviderManager)
    ├──── mode="static" ──────────────────────┐
    │                                         ▼
    └──── mode="live" ──► [LiveStrideProvider (3s timeout)]
                              │ fails / times out
                              ▼
                     [StaticSQLiteProvider] ◄─┘
                              │ Parameterized SQL (indexed)
                              ▼
                     [SQLite: moovit_lite.db]
```

## 2. Key Architectural Decisions & Trade-offs

| Decision | Choice | Rationale |
| --- | --- | --- |
| **Database** | Local SQLite via Python `sqlite3` | Zero external DB servers, atomic local file, relational integrity (`stops` -> `stop_times` -> `trips` -> `routes`), fast B-tree range queries on `(stop_lat, stop_lon)`. |
| **Data Mode Switching** | Strategy pattern (`TransitDataProvider`) + `ProviderManager` | Clean separation between Static GTFS schedule logic and Open Bus Stride API integration; guarantees Live API outages degrade to Static Mode with an explicit `data_source: "fallback"` contract. |
| **Viewport Scaling** | Server-enforced bounding box + `zoom >= 13` + `limit <= 150` + client `300ms` debounce | Prevents loading thousands of Israeli GTFS stops at once; keeps map rendering smooth on mobile. |
| **A-to-B Routing** | In-process batched multi-stop SQL + 1-transfer BFS/Dijkstra | Compares exact stops against nearby stops within `900m` + walking, supports same-stop & `<= 400m` walking transfers, guarantees a low-walk/direct comparison slot, and enriches top transit legs with clipped road-accurate GTFS `polyline` and ordered `LegStop` lists. |
| **Place Search & Geolocation** | `geocoding.py` (curated landmarks + OSM Photon/Nominatim) & one-shot `useUserLocation` | Universal bilingual street/POI lookup with non-destructive Hebrew prefix tolerance and non-tracking GPS default origin. |
| **i18n Directionality** | Context provider toggling `document.documentElement.dir` + Tailwind logical classes (`ms-*`, `me-*`, `start-*`) | Prevents RTL/LTR layout bugs without duplicating CSS stylesheets. |
| **Favorites & Recents** | `localStorage` | Avoids building auth/user tables (explicitly out-of-scope) while preserving user convenience across reloads. |
