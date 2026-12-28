"""Integration tests for FastAPI endpoints, routing, arrivals, and Live-to-Static fallback."""

from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest

from app.config import settings
from app.db import parse_gtfs_time_to_seconds
from app.main import app
from app.providers import LiveStrideProvider, ProviderManager, StaticSQLiteProvider
from app.routers.stops import get_provider_manager


def _override_live(handler, db_path: Path):
    async def _override() -> ProviderManager:
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        return ProviderManager(
            static_provider=StaticSQLiteProvider(db_path=db_path),
            live_provider=LiveStrideProvider(
                db_path=db_path,
                client=client,
                timeout_seconds=1.0,
            ),
        )

    return _override


def test_health_and_config(api_client: TestClient) -> None:
    health = api_client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "connected", "stops_count": 15}
    assert health.headers.get("access-control-allow-origin") == "http://localhost:5173"

    cfg = api_client.get("/api/config")
    assert cfg.status_code == 200
    data = cfg.json()
    assert data == {
        "default_lang": "he",
        "default_data_mode": "static",
        "min_stop_zoom": 13,
        "max_viewport_stops": 150,
        "default_center": [32.025, 34.785],
        "default_zoom": 14,
    }


def test_health_not_initialized(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "does_not_exist.db"))
    with TestClient(app) as client:
        res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "not_initialized", "stops_count": 0}


def test_viewport_stops_guard_cap_and_validation(api_client: TestClient) -> None:
    full = api_client.get(
        "/api/stops",
        params={"min_lat": 31.94, "max_lat": 32.12, "min_lon": 34.73, "max_lon": 34.86, "zoom": 14},
    )
    assert full.status_code == 200
    assert full.json()["count"] == 15
    assert full.json()["truncated"] is False
    assert full.json()["zoom_too_low"] is False

    tight = api_client.get(
        "/api/stops",
        params={"min_lat": 32.00, "max_lat": 32.025, "min_lon": 34.77, "max_lon": 34.785, "zoom": 15},
    )
    assert tight.status_code == 200
    assert {s["stop_id"] for s in tight.json()["stops"]} == {
        "S_HOLON_MALL",
        "S_HOLON_HIT",
        "S_HOLON_SOKOLOV",
        "S_HOLON_SOKOLOV_NEAR",
    }

    low_zoom = api_client.get(
        "/api/stops",
        params={"min_lat": 31.94, "max_lat": 32.12, "min_lon": 34.73, "max_lon": 34.86, "zoom": 12},
    )
    assert low_zoom.status_code == 200
    assert low_zoom.json() == {"stops": [], "count": 0, "truncated": False, "zoom_too_low": True}

    capped = api_client.get(
        "/api/stops",
        params={
            "min_lat": 31.94,
            "max_lat": 32.12,
            "min_lon": 34.73,
            "max_lon": 34.86,
            "zoom": 14,
            "limit": 5,
        },
    )
    assert capped.status_code == 200
    assert capped.json()["count"] == 5
    assert capped.json()["truncated"] is True

    for bad_params in (
        {},
        {"min_lat": 32.10, "max_lat": 31.95, "min_lon": 34.73, "max_lon": 34.86, "zoom": 14},
        {"min_lat": 31.95, "max_lat": 32.10, "min_lon": 34.86, "max_lon": 34.73, "zoom": 14},
        {"min_lat": 31.95, "max_lat": 32.10, "min_lon": 34.73, "max_lon": 34.86, "zoom": 14, "limit": 151},
    ):
        assert api_client.get("/api/stops", params=bad_params).status_code == 422


def test_search_bilingual_ranking_and_wildcard_safety(api_client: TestClient) -> None:
    he = api_client.get("/api/search", params={"q": "חולון"})
    assert he.status_code == 200
    assert len(he.json()["stops"]) >= 3
    assert len(he.json()["routes"]) >= 1

    en = api_client.get("/api/search", params={"q": "holon"})
    assert en.status_code == 200
    assert len(en.json()["stops"]) >= 3

    code = api_client.get("/api/search", params={"q": "20201"})
    assert code.status_code == 200
    assert code.json()["stops"][0]["stop_id"] == "S_HOLON_MALL"

    route_rank = api_client.get("/api/search", params={"q": "1"})
    assert route_rank.status_code == 200
    assert route_rank.json()["routes"][0]["route_id"] == "R1"

    wild = api_client.get("/api/search", params={"q": "%"})
    assert wild.status_code == 200
    assert wild.json() == {"stops": [], "routes": [], "places": []}

    hit_en = api_client.get("/api/search", params={"q": "HIT"})
    assert hit_en.status_code == 200
    assert any(s["stop_id"] == "S_HOLON_HIT" for s in hit_en.json()["stops"])
    assert any(p["place_id"] == "LM_HIT_HOLON" for p in hit_en.json()["places"])

    hit_he = api_client.get("/api/search", params={"q": "המכון הטכנולוגי בחולון"})
    assert hit_he.status_code == 200
    assert any(s["stop_id"] == "S_HOLON_HIT" for s in hit_he.json()["stops"])
    assert any(p["place_id"] == "LM_HIT_HOLON" for p in hit_he.json()["places"])

    for bad in ({"q": ""}, {"q": "   "}, {"q": "x" * 81}, {"q": "1", "limit": 31}):
        assert api_client.get("/api/search", params=bad).status_code == 422


def test_route_detail_shaped_and_stop_fallback(api_client: TestClient) -> None:
    r189 = api_client.get("/api/routes/R189")
    assert r189.status_code == 200
    d189 = r189.json()
    assert len(d189["directions"]) == 2
    assert d189["directions"][0]["polyline_source"] == "shape"
    assert len(d189["directions"][0]["stops"]) == 7
    assert d189["polyline"] == d189["directions"][0]["polyline"]

    r204 = api_client.get("/api/routes/R204")
    assert r204.status_code == 200
    d204 = r204.json()
    assert d204["directions"][0]["polyline_source"] == "stops"
    expected = [[s["stop_lat"], s["stop_lon"]] for s in d204["directions"][0]["stops"]]
    assert d204["polyline"] == expected

    assert api_client.get("/api/routes/UNKNOWN").status_code == 404


def test_arrivals_calendars_and_after_midnight(api_client: TestClient) -> None:
    wk = api_client.get("/api/stops/S_HOLON_MALL/arrivals", params={"at": "2026-12-24T08:00:00", "limit": 6})
    assert wk.status_code == 200
    assert wk.json()["data_source"] == "static"
    assert all(not a["is_realtime"] for a in wk.json()["arrivals"])

    fri = api_client.get("/api/stops/S_HOLON_MALL/arrivals", params={"at": "2026-12-25T16:00:00", "limit": 5})
    assert fri.status_code == 200
    assert {a["route_short_name"] for a in fri.json()["arrivals"]}.issubset({"489", "189"})

    sat = api_client.get("/api/stops/S_HOLON_MALL/arrivals", params={"at": "2026-12-26T09:30:00", "limit": 3})
    assert sat.status_code == 200
    assert sat.json()["arrivals"][0]["arrival_time"] == "10:00:00"
    assert sat.json()["arrivals"][0]["minutes_until"] == 30

    night = api_client.get("/api/stops/S_HOLON_MALL/arrivals", params={"at": "2026-12-25T00:15:00", "limit": 6})
    assert night.status_code == 200
    arr = night.json()["arrivals"]
    assert arr[0]["arrival_time"] == "24:45:00" and arr[0]["minutes_until"] == 30
    assert arr[2]["arrival_time"] == "25:15:00" and arr[2]["minutes_until"] == 60
    assert arr[3]["arrival_time"] == "25:45:00" and arr[3]["minutes_until"] == 90
    assert arr[4]["arrival_time"] == "06:00:00" and arr[4]["minutes_until"] == 345

    assert api_client.get("/api/stops/S_HOLON_MALL/arrivals", params={"at": "invalid"}).status_code == 422
    assert api_client.get("/api/stops/UNKNOWN/arrivals", params={"mode": "static"}).status_code == 404


def test_arrivals_live_and_fallback_via_mocked_httpx(
    api_client: TestClient,
    seeded_db_path: Path,
) -> None:
    def healthy_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["siri_stop__code"] == "20201"
        return httpx.Response(
            200,
            json=[
                {
                    "gtfs_route__route_short_name": "189",
                    "gtfs_ride_stop__arrival_time": "2026-12-27T16:15:00",
                    "gtfs_route__route_long_name": "תל אביב - כרמלית",
                    "siri_ride__id": 12345,
                }
            ],
        )

    app.dependency_overrides[get_provider_manager] = _override_live(healthy_handler, seeded_db_path)
    live = api_client.get(
        "/api/stops/S_HOLON_MALL/arrivals",
        params={"mode": "live", "at": "2026-12-27T16:10:00"},
    )
    assert live.status_code == 200
    assert live.json()["data_source"] == "live"
    assert live.json()["arrivals"][0]["is_realtime"] is True
    assert live.json()["arrivals"][0]["route_id"] == "R189"
    assert live.json()["arrivals"][0]["minutes_until"] == 5

    # Unknown stop still returns 404 in live mode.
    assert api_client.get("/api/stops/UNKNOWN/arrivals", params={"mode": "live"}).status_code == 404

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    cases = [
        (timeout_handler, "live_api_timeout"),
        (lambda req: httpx.Response(503), "live_api_error"),
        (lambda req: httpx.Response(200, json=[]), "no_live_data"),
        (
            lambda req: httpx.Response(
                200, content=b"{invalid", headers={"content-type": "application/json"}
            ),
            "live_parse_error",
        ),
    ]
    for handler, expected_reason in cases:
        app.dependency_overrides[get_provider_manager] = _override_live(handler, seeded_db_path)
        res = api_client.get(
            "/api/stops/S_HOLON_MALL/arrivals",
            params={"mode": "live", "at": "2026-12-24T08:00:00"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["data_source"] == "fallback"
        assert body["requested_mode"] == "live"
        assert body["fallback_reason"] == expected_reason
        assert len(body["arrivals"]) > 0


def test_plan_direct_same_stop_walking_and_errors(api_client: TestClient) -> None:
    direct = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_HOLON_MALL",
            "destination_stop_id": "S_TLV_CARMELIT",
            "departure_time": "08:15",
            "date": "2026-12-24",
        },
    )
    assert direct.status_code == 200
    d0 = direct.json()["itineraries"][0]
    assert d0["transfers"] == 0
    assert d0["departure_time"] == "08:20:00"
    assert d0["arrival_time"] == "08:48:00"
    d0_leg = d0["legs"][0]
    assert d0_leg["route_id"] == "R189"
    assert len(d0_leg["stops"]) == d0_leg["stops_count"] + 1
    assert d0_leg["stops"][0]["stop_id"] == "S_HOLON_MALL"
    assert d0_leg["stops"][-1]["stop_id"] == "S_TLV_CARMELIT"
    assert len(d0_leg["polyline"]) > len(d0_leg["stops"])  # Clipped multi-point GTFS shape
    assert abs(d0_leg["polyline"][0][0] - d0_leg["from_stop"]["stop_lat"]) < 0.005
    assert abs(d0_leg["polyline"][-1][0] - d0_leg["to_stop"]["stop_lat"]) < 0.005

    # Unshaped route fallback (R204 has shape_id=None) -> stop-coordinate polyline
    unshaped = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_RISHON_CBS",
            "destination_stop_id": "S_WOLFSON",
            "departure_time": "08:00",
            "date": "2026-12-24",
        },
    )
    assert unshaped.status_code == 200
    r204_it = next(
        it for it in unshaped.json()["itineraries"] if it["legs"][0]["route_id"] == "R204"
    )
    r204_leg = r204_it["legs"][0]
    assert len(r204_leg["stops"]) == 3
    assert [s["stop_id"] for s in r204_leg["stops"]] == [
        "S_RISHON_CBS",
        "S_BAT_YAM_MALL",
        "S_WOLFSON",
    ]
    assert r204_leg["polyline"] == [[s["stop_lat"], s["stop_lon"]] for s in r204_leg["stops"]]

    same_stop = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_HOLON_MALL",
            "destination_stop_id": "S_TLV_SAVIDOR",
            "departure_time": "08:00",
            "date": "2026-12-24",
        },
    )
    assert same_stop.status_code == 200
    tx = same_stop.json()["itineraries"][0]
    assert tx["transfers"] == 1
    assert len(tx["legs"]) == 2
    buffer_sec = parse_gtfs_time_to_seconds(tx["legs"][1]["departure_time"]) - parse_gtfs_time_to_seconds(
        tx["legs"][0]["arrival_time"]
    )
    assert buffer_sec >= 120

    walking = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_RISHON_CBS",
            "destination_stop_id": "S_TLV_DIZENGOFF",
            "departure_time": "08:00",
            "date": "2026-12-24",
        },
    )
    assert walking.status_code == 200
    walk_it = next(
        it
        for it in walking.json()["itineraries"]
        if len(it["legs"]) == 3 and it["legs"][1]["type"] == "walk"
    )
    assert walk_it["legs"][1]["from_stop"]["stop_id"] == "S_HOLON_SOKOLOV"
    assert walk_it["legs"][1]["to_stop"]["stop_id"] == "S_HOLON_SOKOLOV_NEAR"
    assert 150 <= walk_it["legs"][1]["distance_meters"] <= 250

    saturday = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_RISHON_CBS",
            "destination_stop_id": "S_TLV_DIZENGOFF",
            "departure_time": "08:00",
            "date": "2026-12-26",
        },
    )
    assert saturday.status_code == 200
    assert saturday.json()["itineraries"] == []

    assert (
        api_client.get(
            "/api/plan",
            params={"origin_stop_id": "S_HOLON_MALL", "destination_stop_id": "S_HOLON_MALL"},
        ).status_code
        == 400
    )
    assert (
        api_client.get(
            "/api/plan",
            params={
                "origin_stop_id": "S_HOLON_MALL",
                "destination_stop_id": "S_TLV_CARMELIT",
                "departure_time": "25:99",
            },
        ).status_code
        == 400
    )
    assert (
        api_client.get(
            "/api/plan",
            params={
                "origin_stop_id": "S_HOLON_MALL",
                "destination_stop_id": "S_TLV_CARMELIT",
                "date": "2026-13-40",
            },
        ).status_code
        == 400
    )
    assert (
        api_client.get(
            "/api/plan",
            params={"origin_stop_id": "UNKNOWN", "destination_stop_id": "S_TLV_CARMELIT"},
        ).status_code
        == 404
    )

    # Geocoded place coordinate routing to HIT Holon
    to_hit = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_RISHON_CBS",
            "destination_lat": 32.01475,
            "destination_lon": 34.77343,
            "destination_name": "מכון טכנולוגי חולון (HIT)",
            "departure_time": "08:00",
            "date": "2026-12-24",
        },
    )
    assert to_hit.status_code == 200
    hit_its = to_hit.json()["itineraries"]
    assert len(hit_its) >= 1
    assert to_hit.json()["destination"]["stop_name"] == "מכון טכנולוגי חולון (HIT)"

    # Nearby-stop + walk comparison: from S_HOLON_MALL -> S_WOLFSON discovers walking to S_HOLON_HIT + direct R74
    nearby_cmp = api_client.get(
        "/api/plan",
        params={
            "origin_stop_id": "S_HOLON_MALL",
            "destination_stop_id": "S_WOLFSON",
            "departure_time": "08:15",
            "date": "2026-12-24",
        },
    )
    assert nearby_cmp.status_code == 200
    hit_direct = next(
        (
            it
            for it in nearby_cmp.json()["itineraries"]
            if it["transfers"] == 0
            and len(it["legs"]) == 2
            and it["legs"][0]["type"] == "walk"
            and it["legs"][0]["to_stop"]["stop_id"] == "S_HOLON_HIT"
            and it["legs"][1]["route_id"] == "R74"
        ),
        None,
    )
    assert hit_direct is not None
    assert 500 <= hit_direct["legs"][0]["distance_meters"] <= 850

    # Incomplete coordinates -> 400
    assert (
        api_client.get(
            "/api/plan",
            params={"origin_stop_id": "S_RISHON_CBS", "destination_lat": 32.01475},
        ).status_code
        == 400
    )

    # Identical coordinates -> 400
    assert (
        api_client.get(
            "/api/plan",
            params={
                "origin_lat": 32.01475,
                "origin_lon": 34.77343,
                "destination_lat": 32.01475,
                "destination_lon": 34.77343,
            },
        ).status_code
        == 400
    )


def test_live_stride_timezone_and_midnight_rollover() -> None:
    from datetime import datetime, timezone
    from app.providers.live_stride import _parse_arrival_datetime

    local_now = datetime(2026, 12, 27, 16, 10, 0)
    local_tz = datetime.now().astimezone().tzinfo
    future_local = local_now + (datetime(2026, 12, 27, 16, 15, 0) - local_now)
    aware_iso = future_local.replace(tzinfo=local_tz).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    parsed_aware = _parse_arrival_datetime(aware_iso, local_now)
    assert parsed_aware is not None
    assert parsed_aware.tzinfo is None
    assert round((parsed_aware - local_now).total_seconds()) == 300

    # Midnight rollover for HH:MM:SS timestamps: 23:55 -> 00:05 (+10 min, not -1430 min)
    late_now = datetime(2026, 12, 27, 23, 55, 0)
    parsed_rollover = _parse_arrival_datetime("00:05:00", late_now)
    assert parsed_rollover is not None
    assert int((parsed_rollover - late_now).total_seconds()) == 600


def test_photon_geocoding_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    from app.services.geocoding import search_places

    monkeypatch.setattr(settings, "geocoding_enabled", True)

    def photon_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {
                            "osm_type": "W",
                            "osm_id": 12345,
                            "name": "רחוב סוקולוב 10",
                            "street": "סוקולוב",
                            "housenumber": "10",
                            "city": "חולון",
                        },
                        "geometry": {"type": "Point", "coordinates": [34.7775, 32.0180]},
                    },
                    {
                        # Outside corridor (Haifa) -> must be filtered out
                        "type": "Feature",
                        "properties": {"osm_type": "N", "osm_id": 999, "name": "חיפה"},
                        "geometry": {"type": "Point", "coordinates": [34.99, 32.80]},
                    },
                ],
            },
        )

    async def _run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(photon_handler)) as client:
            return await search_places("סוקולוב 10 חולון", limit=5, client=client)

    results = asyncio.run(_run())
    assert len(results) == 1
    assert results[0].source == "osm"
    assert results[0].name == "רחוב סוקולוב 10"
    assert results[0].address == "סוקולוב 10, חולון"
