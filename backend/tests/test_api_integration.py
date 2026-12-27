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
    assert health.json() == {"status": "ok", "database": "connected", "stops_count": 14}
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
    assert full.json()["count"] == 14
    assert full.json()["truncated"] is False
    assert full.json()["zoom_too_low"] is False

    tight = api_client.get(
        "/api/stops",
        params={"min_lat": 32.00, "max_lat": 32.025, "min_lon": 34.77, "max_lon": 34.785, "zoom": 15},
    )
    assert tight.status_code == 200
    assert {s["stop_id"] for s in tight.json()["stops"]} == {
        "S_HOLON_MALL",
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
    assert wild.json() == {"stops": [], "routes": []}

    for bad in ({"q": ""}, {"q": "   "}, {"q": "x" * 81}, {"q": "1", "limit": 31}):
        assert api_client.get("/api/search", params=bad).status_code == 422


def test_route_detail_shaped_and_stop_fallback(api_client: TestClient) -> None:
    r189 = api_client.get("/api/routes/R189")
    assert r189.status_code == 200
    d189 = r189.json()
    assert len(d189["directions"]) == 2
    assert d189["directions"][0]["polyline_source"] == "shape"
    assert len(d189["directions"][0]["stops"]) == 6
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
    assert d0["arrival_time"] == "08:47:00"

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
