# Spec: A-to-B Routing Engine (`routing-engine`)

## 1. Intent
Find fast, valid 0-transfer (direct) and 1-transfer transit itineraries between any two stops in the local SQLite database for a given service date and departure time, without external routing APIs.

---

## 2. Graph & Algorithm Design

### 2.1 Inputs
- Origin: `origin_stop_id: str` OR geocoded place `(origin_lat, origin_lon, origin_name)`.
- Destination: `destination_stop_id: str` OR geocoded place `(destination_lat, destination_lon, destination_name)`.
- For **both** stops and places, candidate discovery includes spatially diverse stops within `900m` (`MAX_NEARBY_WALK_METERS`, ~12 min walk at `1.2 m/s`, falling back to up to 3 nearest stops within `2500m` if empty for a place), with access/egress `walk` legs added whenever `distance >= 25m`.
- `service_date: date` (defaults to today)
- `departure_seconds: int` (seconds from `00:00:00` on `service_date`, e.g., `08:30` -> `30600`)

### 2.2 Active Trip Filtering
- Determine `active_service_ids` for `service_date` from `calendar` (`start_date <= YYYYMMDD <= end_date` and weekday column = 1).
- Only consider trips belonging to `active_service_ids`.

### 2.3 0-Transfer (Direct) Search
- Find all trips `t` in active services where:
  - `origin_stop_id` appears at `stop_sequence = seq_a` with `dep_a >= departure_seconds`
  - `destination_stop_id` appears at `stop_sequence = seq_b` with `seq_b > seq_a`
- Compute `duration_minutes = (arr_b - dep_a) // 60` and `total_minutes = (arr_b - departure_seconds) // 60`.

### 2.4 1-Transfer Search (BFS / Dijkstra over Stop-Trip Graph)
- **Leg 1 Expansion (from `origin_stop_id`):**
  - For each direct trip `t1` departing `origin_stop_id` at `dep_1 >= departure_seconds`:
  - Collect reachable intermediate stops `(transfer_stop_id, arr_1)` where `seq_mid > seq_origin`.
- **Transfer Edge:**
  - **Same-stop transfer:** `walk_seconds = 0`, `min_buffer_seconds = 120` (2 minutes).
  - **Nearby-stop walking transfer:** Any stop `s2` within `400m` Haversine distance of `transfer_stop_id` (`s2 != origin_stop_id`), with `walk_seconds = ceil(distance_m / 1.2)` and `min_buffer_seconds = 120`.
  - Earliest board time at `s2`: `earliest_board_2 = arr_1 + walk_seconds + 120`.
- **Leg 2 Completion (to `destination_stop_id`):**
  - Find trips `t2` (`t2.route_id != t1.route_id` preferred) passing `s2` at `dep_2 >= earliest_board_2` and reaching `destination_stop_id` at `seq_dest > seq_s2` with arrival `arr_2`.
  - Keep the earliest `arr_2` per `(t1.route_id, t2.route_id)` pair to avoid duplicate noisy variants.

---

## 3. Ranking & Output Contract

- Sort all valid itineraries by true door-to-door `(final_arrival_seconds ASC, transfers ASC, total_walk_meters ASC, total_minutes ASC)`.
- Batched multi-stop SQL (`IN (...)`) compares exact stops against nearby-stop + walking alternatives (`<= 900m`) in one pass for both 0-transfer and 1-transfer searches.
- Return top `5` distinct itineraries, preserving a comparison diversity slot for the fastest low-walk (`<= 300m`) or direct (`transfers == 0`) alternative when the top 5 would otherwise omit one.
- **Itinerary Schema:**
  ```json
  {
    "origin": { "stop_id": "...", "stop_name": "...", "stop_name_en": "..." },
    "destination": { "stop_id": "...", "stop_name": "...", "stop_name_en": "..." },
    "itineraries": [
      {
        "transfers": 1,
        "departure_time": "08:35:00",
        "arrival_time": "09:04:00",
        "total_minutes": 34,
        "legs": [
          {
            "type": "transit",
            "route_id": "R189",
            "route_short_name": "189",
            "route_color": "2563EB",
            "from_stop": { ... },
            "to_stop": { ... },
            "departure_time": "08:35:00",
            "arrival_time": "08:48:00",
            "stops_count": 4,
            "polyline": [[32.0112, 34.7795], [32.014, 34.776], ...],
            "stops": [
              { "stop_id": "...", "stop_name": "...", "stop_lat": 32.0112, "stop_lon": 34.7795, "arrival_time": "08:35:00", "departure_time": "08:35:00", "stop_sequence": 1 }
            ]
          },
          {
            "type": "walk",
            "from_stop": { ... },
            "to_stop": { ... },
            "distance_meters": 120,
            "duration_minutes": 2
          },
          {
            "type": "transit",
            "route_id": "R1",
            "route_short_name": "1",
            "route_color": "16A34A",
            "from_stop": { ... },
            "to_stop": { ... },
            "departure_time": "08:52:00",
            "arrival_time": "09:04:00",
            "stops_count": 5
          }
        ]
      }
    ]
  }
  ```
- If no 0- or 1-transfer route exists, return `200` with `"itineraries": []` (never `500`).
- **Leg Geometry & Stops Enrichment:** For the top ranked itineraries only (`<= max_results`), each `TransitLeg` includes:
  - `stops`: ordered `LegStop` items (`stop_sequence`, `arrival_time`, `departure_time`, plus `StopBase` metadata) from boarding stop to alighting stop inclusive.
  - `polyline`: road-accurate GTFS `shapes` points clipped monotonically between the boarding and alighting stops (falling back to ordered stop coordinates when a trip has no shape or clipping diverges by `> 500m`).
