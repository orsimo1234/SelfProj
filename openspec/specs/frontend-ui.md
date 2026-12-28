# Spec: Frontend UI, Map Viewport & i18n (`frontend-ui`)

## 1. Intent
Deliver a sleek, clutter-free, mobile-first transit experience built with React, Tailwind CSS, and Leaflet + OpenStreetMap—featuring debounced viewport map loading, floating search, smooth bottom sheet / side panel, dual-mode status indicator, persisted favorites/recents, and instant Hebrew (RTL) / English (LTR) switching.

---

## 2. Layout & Responsive Shell

- **Full-Bleed Map Canvas (`100dvh`):** Leaflet + OpenStreetMap tile layer (`https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`).
- **Floating Top Bar:**
  - Search input (stops, lines, and geocoded places/addresses including curated bilingual corridor landmarks and OpenStreetMap Photon) with instant dropdown results.
  - Compact action pills:
    - **Data Mode Toggle (`Static` / `Live`)** + status badge (`Static`, `Live`, or `Fallback to Static` warning state).
    - **Language Toggle (`עב` / `EN`)** switching `document.documentElement.lang` and `dir` (`rtl` / `ltr`) immediately.
    - **Planner Tab / Button** to open A-to-B routing.
- **Responsive Detail Container:**
  - **Mobile (`< 768px`):** Smooth bottom sheet (collapsed peek / expanded) for selected stop arrivals, route polyline info, planner results, or favorites/recents.
  - **Desktop (`>= 768px`):** Clean floating side panel (`start-4 top-20 bottom-4 w-96`) anchored cleanly using RTL-safe logical properties (`start-*`, `ms-*`, `pe-*`).

---

## 3. Map Viewport Optimization Rules (Checkable)

1. Listen to Leaflet `moveend` and `zoomend` events.
2. Debounce API calls by `300ms`.
3. Cancel in-flight `fetch` requests via `AbortController` whenever a newer viewport request starts.
4. Below `min_stop_zoom` (13), clear stop markers and display a subtle non-intrusive zoom hint ("Zoom in to view stops").
5. Never fetch or store all stops at once; render at most `max_viewport_stops` (150) markers.
6. Selecting a route (from search, arrivals, or planner) fetches `GET /api/routes/{route_id}` and renders its Leaflet `<Polyline>` + fits bounds smoothly.

---

## 4. Core Views & Local Persistence

1. **Favorites & Recent Searches (`localStorage`):**
   - Users can star/unstar any stop; favorites appear in the default sheet view for 1-tap access.
   - Selecting a search result appends to recent searches (deduplicated, capped at 8 items).
2. **Stop Arrivals Board:**
   - Displays stop name (localized if `stop_name_en` exists and `lang === "en"`), stop code, star button, and sorted upcoming arrivals ("Arriving in X min" / "Now").
   - Displays clear badge showing `"Static Schedule"`, `"Live API"`, or `"Live Unavailable — Showing Static Schedule"` when `data_source === "fallback"`.
   - Clicking an arrival highlights that line's route polyline on the map.
3. **A-to-B Route Planner:**
   - Origin & Destination stop/place pickers (auto-complete from `/api/search` for stops, landmarks, and geocoded addresses, plus "Use selected stop" / "My location" / swap button).
   - Optional departure time and date inputs.
   - Displays 0- and 1-transfer itineraries comparing exact stops against faster nearby-stop + walking options (`<= 900m`), with `"Fastest"` / `"הכי מהיר"` and total walking-time badges, line badges, access/egress/transfer walking steps, and total door-to-door duration, rendered on the map when selected.
   - Transit legs render road-accurate GTFS `polyline` paths (with white casing for contrast), small intermediate stop dots with name/time tooltips, prominent boarding/transfer/alighting markers, and an optional dashed direct walking leg; background viewport stops are temporarily hidden while an itinerary is active.
   - Each transit leg provides a collapsible `"Show X stops"` / `"הצג X תחנות"` timeline displaying ordered stops and scheduled times; clicking a stop pans/zooms the map to it without closing the planner.
4. **One-Shot Browser Geolocation:**
   - Uses a single non-blocking `navigator.geolocation.getCurrentPosition` lookup on mount (no continuous background GPS tracking or turn-by-turn navigation).
   - Renders a blue "You are here" dot with translucent halo on the map and auto-centers once if the user is inside the Holon / Rishon LeZion / Tel Aviv corridor (`31.90–32.16`, `34.70–34.90`).
   - Provides a floating RTL-safe Locate Me button above zoom controls; shows a dismissible hint when permission is denied or unavailable.
   - Automatically defaults Origin in the Route Planner to the user's GPS location when no explicit origin stop is provided, falling back to the map center only if GPS is unavailable or denied.

---

## 5. Bilingual i18n & `DEFAULT_LANG` Configuration

- **Config Priority:**
  1. Runtime user choice in session (if toggled manually).
  2. `VITE_DEFAULT_LANG` env var (or `/api/config` `default_lang` if unset).
  3. Fallback `"he"`.
- **Environment Rule:**
  - Local dev `.env.example`: `DEFAULT_LANG=he`, `VITE_DEFAULT_LANG=he` (Hebrew, `dir="rtl"`).
  - Production `.env.production` / prod config: `DEFAULT_LANG=en`, `VITE_DEFAULT_LANG=en` (English, `dir="ltr"`).
- **Zero Hardcoded Strings:** All labels, badges, errors, and empty states live in `src/i18n/he.json` and `src/i18n/en.json`.
