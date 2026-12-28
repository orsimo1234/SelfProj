"""Application configuration loaded from environment variables and .env files."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Authoritative backend settings with safe local development defaults."""

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    default_lang: Literal["he", "en"] | None = None
    default_data_mode: Literal["static", "live"] = "static"
    db_path: str = "data/moovit_lite.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    min_stop_zoom: int = 13
    max_viewport_stops: int = 150
    default_center_lat: float = 32.025
    default_center_lon: float = 34.785
    default_zoom: int = 14
    stride_api_base_url: str = "https://open-bus-stride-api.hasadna.org.il"
    stride_timeout_seconds: float = 3.0
    geocoding_enabled: bool = True
    geocoding_base_url: str = "https://photon.komoot.io/api/"
    geocoding_timeout_seconds: float = 2.0

    @model_validator(mode="after")
    def resolve_default_lang(self) -> "Settings":
        """Default to English in production and Hebrew in local development when unset."""
        if self.default_lang is None:
            self.default_lang = (
                "en" if self.app_env.strip().lower() == "production" else "he"
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Return parsed list of allowed CORS origin URLs."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_db_path(self) -> Path:
        """Resolve SQLite database path relative to backend/ when not absolute."""
        candidate = Path(self.db_path)
        if candidate.is_absolute():
            return candidate
        return (BACKEND_DIR / candidate).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()


settings = get_settings()
