"""Coordinator implementing runtime Static/Live switching with automatic fallback."""

from datetime import datetime
import logging

import httpx

from app.models import ArrivalsResult, RequestedDataMode
from app.providers.base import ProviderError, StopNotFoundError, TransitDataProvider
from app.services.mappers import DatabaseNotInitializedError

logger = logging.getLogger(__name__)


class ProviderManager:
    """Selects between static and live providers and degrades gracefully on live failures."""

    def __init__(
        self,
        static_provider: TransitDataProvider,
        live_provider: TransitDataProvider | None = None,
    ) -> None:
        self._static_provider = static_provider
        self._live_provider = live_provider

    async def get_stop_arrivals(
        self,
        stop_id: str,
        now_dt: datetime,
        mode: RequestedDataMode = "static",
        limit: int = 10,
    ) -> ArrivalsResult:
        """Return arrivals using requested mode, falling back to static on live errors."""
        if mode == "static":
            static_result = await self._static_provider.get_stop_arrivals(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
            )
            return static_result.model_copy(
                update={
                    "data_source": "static",
                    "requested_mode": "static",
                    "fallback_reason": None,
                }
            )

        if self._live_provider is None:
            logger.warning("Live provider not configured; falling back to static for stop %s.", stop_id)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason="live_provider_not_configured",
            )

        try:
            live_result = await self._live_provider.get_stop_arrivals(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
            )
        except (StopNotFoundError, DatabaseNotInitializedError):
            # Never mask an unknown stop ID or uninitialized DB as a live API fallback.
            raise
        except httpx.TimeoutException as exc:
            logger.warning("Live provider timed out for stop %s: %s", stop_id, exc)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason="live_api_timeout",
            )
        except httpx.HTTPError as exc:
            logger.warning("Live provider HTTP error for stop %s: %s", stop_id, exc)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason="live_api_error",
            )
        except ProviderError as exc:
            logger.warning("Live provider error (%s) for stop %s: %s", exc.reason, stop_id, exc)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason=exc.reason,
            )
        except Exception as exc:
            logger.warning("Unexpected live provider failure for stop %s: %s", stop_id, exc)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason="live_api_error",
            )

        if not live_result.arrivals:
            logger.warning("Live provider returned no arrivals for stop %s; falling back.", stop_id)
            return await self._fallback_to_static(
                stop_id=stop_id,
                now_dt=now_dt,
                limit=limit,
                reason="no_live_data",
            )

        return live_result.model_copy(
            update={
                "data_source": "live",
                "requested_mode": "live",
                "fallback_reason": None,
            }
        )

    async def _fallback_to_static(
        self,
        stop_id: str,
        now_dt: datetime,
        limit: int,
        reason: str,
    ) -> ArrivalsResult:
        """Delegate to static provider and attach explicit fallback contract metadata."""
        static_result = await self._static_provider.get_stop_arrivals(
            stop_id=stop_id,
            now_dt=now_dt,
            limit=limit,
        )
        return static_result.model_copy(
            update={
                "data_source": "fallback",
                "requested_mode": "live",
                "fallback_reason": reason,
            }
        )
