"""FastAPI application entrypoint for Moovit Lite."""

import sqlite3
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.db import db_session


class HealthResponse(BaseModel):
    """Response schema for GET /api/health."""

    status: Literal["ok", "degraded"]
    database: Literal["connected", "not_initialized", "error"]
    stops_count: int


class ClientConfigResponse(BaseModel):
    """Safe client runtime configuration returned by GET /api/config."""

    default_lang: Literal["he", "en"]
    default_data_mode: Literal["static", "live"]
    min_stop_zoom: int
    max_viewport_stops: int
    default_center: list[float]
    default_zoom: int


app = FastAPI(title="Moovit Lite API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def get_health() -> HealthResponse:
    """Check API liveness and SQLite database status without failing before DB seeding."""
    db_file = settings.resolved_db_path
    if not db_file.exists():
        return HealthResponse(status="ok", database="not_initialized", stops_count=0)

    try:
        with db_session(db_file) as conn:
            cursor = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = ? AND name = ?",
                ("table", "stops"),
            )
            has_stops_table = cursor.fetchone() is not None
            if not has_stops_table:
                return HealthResponse(status="ok", database="connected", stops_count=0)

            count_row = conn.execute("SELECT COUNT(*) FROM stops").fetchone()
            stops_count = int(count_row[0]) if count_row else 0
            return HealthResponse(status="ok", database="connected", stops_count=stops_count)
    except sqlite3.Error:
        return HealthResponse(status="degraded", database="error", stops_count=0)


@app.get("/api/config", response_model=ClientConfigResponse, tags=["system"])
def get_client_config() -> ClientConfigResponse:
    """Expose safe client defaults without leaking secrets or filesystem paths."""
    return ClientConfigResponse(
        default_lang=settings.default_lang,
        default_data_mode=settings.default_data_mode,
        min_stop_zoom=settings.min_stop_zoom,
        max_viewport_stops=settings.max_viewport_stops,
        default_center=[settings.default_center_lat, settings.default_center_lon],
        default_zoom=settings.default_zoom,
    )
