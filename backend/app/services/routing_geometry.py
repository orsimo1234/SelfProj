"""Road-accurate GTFS shape clipping and stop-sequence enrichment for planned legs."""

import math
import sqlite3

from app.models import Itinerary, ItineraryLeg, LegStop, TransitLeg
from app.services.geo import haversine_meters


def _load_leg_stops(conn: sqlite3.Connection, leg: TransitLeg) -> list[LegStop]:
    """Load ordered stops with scheduled times for a transit leg from stop_times."""
    rows = conn.execute(
        """
        SELECT s.stop_id, s.stop_code, s.stop_name, s.stop_name_en,
               s.stop_lat, s.stop_lon,
               st.arrival_time, st.departure_time, st.stop_sequence
        FROM stop_times st
        JOIN stops s ON s.stop_id = st.stop_id
        WHERE st.trip_id = ?
        ORDER BY st.stop_sequence ASC
        """,
        (leg.trip_id,),
    ).fetchall()
    if not rows:
        return []

    start_idx: int | None = None
    for idx, row in enumerate(rows):
        if str(row["stop_id"]) == leg.from_stop.stop_id and str(row["departure_time"]) == leg.departure_time:
            start_idx = idx
            break
    if start_idx is None:
        for idx, row in enumerate(rows):
            if str(row["stop_id"]) == leg.from_stop.stop_id:
                start_idx = idx
                break
    if start_idx is None:
        return []

    end_idx: int | None = None
    for idx in range(start_idx + 1, len(rows)):
        row = rows[idx]
        if str(row["stop_id"]) == leg.to_stop.stop_id and str(row["arrival_time"]) == leg.arrival_time:
            end_idx = idx
            break
    if end_idx is None:
        for idx in range(start_idx + 1, len(rows)):
            if str(rows[idx]["stop_id"]) == leg.to_stop.stop_id:
                end_idx = idx
                break
    if end_idx is None:
        return []

    return [
        LegStop(
            stop_id=str(row["stop_id"]),
            stop_code=row["stop_code"],
            stop_name=str(row["stop_name"]),
            stop_name_en=row["stop_name_en"],
            stop_lat=float(row["stop_lat"]),
            stop_lon=float(row["stop_lon"]),
            arrival_time=str(row["arrival_time"]),
            departure_time=str(row["departure_time"]),
            stop_sequence=int(row["stop_sequence"]),
        )
        for row in rows[start_idx : end_idx + 1]
    ]


def _clip_shape_to_stops(
    shape_pts: list[tuple[float, float]],
    leg_stops: list[LegStop],
) -> list[list[float]]:
    """Clip a GTFS shape polyline between boarding and alighting stops monotonically."""
    if len(leg_stops) < 2 or len(shape_pts) < 2:
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    from_stop = leg_stops[0]
    to_stop = leg_stops[-1]
    n = len(shape_pts)
    cos_lat = max(0.2, math.cos(math.radians(from_stop.stop_lat)))
    scale_lat = 111_000.0
    scale_lon = 111_000.0 * cos_lat

    start_dists = [
        math.hypot((pt[0] - from_stop.stop_lat) * scale_lat, (pt[1] - from_stop.stop_lon) * scale_lon)
        for pt in shape_pts
    ]

    candidate_starts: list[tuple[float, int]] = []
    for idx, dist in enumerate(start_dists):
        if dist <= 150.0:
            left_ok = idx == 0 or dist <= start_dists[idx - 1]
            right_ok = idx == n - 1 or dist <= start_dists[idx + 1]
            if left_ok and right_ok:
                candidate_starts.append((dist, idx))

    if candidate_starts:
        candidate_starts.sort(key=lambda item: (item[0], item[1]))
        start_indices = [idx for _, idx in candidate_starts[:4]]
    else:
        start_indices = [min(range(n), key=lambda idx: start_dists[idx])]

    best_score: tuple[float, int] | None = None
    best_range: tuple[int, int] | None = None

    for s_idx in start_indices:
        cur_idx = s_idx
        total_dist = start_dists[s_idx]
        for st in leg_stops[1:]:
            s_lat = st.stop_lat
            s_lon = st.stop_lon
            dists_tail = [
                math.hypot((shape_pts[j][0] - s_lat) * scale_lat, (shape_pts[j][1] - s_lon) * scale_lon)
                for j in range(cur_idx, n)
            ]
            best_offset: int | None = None
            tail_len = len(dists_tail)
            for off, d in enumerate(dists_tail):
                if d <= 100.0:
                    left_ok = off == 0 or d <= dists_tail[off - 1]
                    right_ok = off == tail_len - 1 or d <= dists_tail[off + 1]
                    if left_ok and right_ok:
                        best_offset = off
                        break
            if best_offset is None:
                best_offset = min(range(tail_len), key=lambda off: dists_tail[off])
            total_dist += dists_tail[best_offset]
            cur_idx += best_offset

        score = (total_dist, cur_idx - s_idx)
        if best_score is None or score < best_score:
            best_score = score
            best_range = (s_idx, cur_idx)

    if best_range is None:
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    start_idx, end_idx = best_range
    if (
        end_idx <= start_idx
        or haversine_meters(shape_pts[start_idx][0], shape_pts[start_idx][1], from_stop.stop_lat, from_stop.stop_lon) > 500.0
        or haversine_meters(shape_pts[end_idx][0], shape_pts[end_idx][1], to_stop.stop_lat, to_stop.stop_lon) > 500.0
    ):
        return [[s.stop_lat, s.stop_lon] for s in leg_stops]

    clipped = [[shape_pts[i][0], shape_pts[i][1]] for i in range(start_idx, end_idx + 1)]
    if haversine_meters(from_stop.stop_lat, from_stop.stop_lon, clipped[0][0], clipped[0][1]) > 5.0:
        clipped.insert(0, [from_stop.stop_lat, from_stop.stop_lon])
    if haversine_meters(to_stop.stop_lat, to_stop.stop_lon, clipped[-1][0], clipped[-1][1]) > 5.0:
        clipped.append([to_stop.stop_lat, to_stop.stop_lon])
    return clipped


def enrich_itineraries_geometry(
    conn: sqlite3.Connection,
    itineraries: list[Itinerary],
) -> list[Itinerary]:
    """Attach clipped GTFS polylines and ordered stops to top-ranked transit legs."""
    trip_shape_cache: dict[str, str] = {}
    shape_pts_cache: dict[str, list[tuple[float, float]]] = {}
    enriched_itineraries: list[Itinerary] = []

    for itinerary in itineraries:
        new_legs: list[ItineraryLeg] = []
        for leg in itinerary.legs:
            if not isinstance(leg, TransitLeg):
                new_legs.append(leg)
                continue

            stops = _load_leg_stops(conn, leg)
            if leg.trip_id not in trip_shape_cache:
                row = conn.execute(
                    "SELECT shape_id FROM trips WHERE trip_id = ?",
                    (leg.trip_id,),
                ).fetchone()
                trip_shape_cache[leg.trip_id] = str(row["shape_id"] or "").strip() if row else ""
            shape_id = trip_shape_cache[leg.trip_id]

            shape_pts: list[tuple[float, float]] = []
            if shape_id:
                if shape_id not in shape_pts_cache:
                    shape_rows = conn.execute(
                        """
                        SELECT shape_pt_lat, shape_pt_lon
                        FROM shapes
                        WHERE shape_id = ?
                        ORDER BY shape_pt_sequence ASC
                        """,
                        (shape_id,),
                    ).fetchall()
                    shape_pts_cache[shape_id] = [
                        (float(r["shape_pt_lat"]), float(r["shape_pt_lon"])) for r in shape_rows
                    ]
                shape_pts = shape_pts_cache[shape_id]

            if len(stops) >= 2:
                polyline = (
                    _clip_shape_to_stops(shape_pts, stops)
                    if shape_pts
                    else [[s.stop_lat, s.stop_lon] for s in stops]
                )
            else:
                polyline = [
                    [leg.from_stop.stop_lat, leg.from_stop.stop_lon],
                    [leg.to_stop.stop_lat, leg.to_stop.stop_lon],
                ]

            new_legs.append(leg.model_copy(update={"stops": stops, "polyline": polyline}))

        enriched_itineraries.append(itinerary.model_copy(update={"legs": new_legs}))

    return enriched_itineraries
