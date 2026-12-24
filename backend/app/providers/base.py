"""Strategy interface and domain errors for transit data providers."""

from datetime import datetime
from typing import Protocol, runtime_checkable

from app.models import ArrivalsResult


class StopNotFoundError(Exception):
    """Raised when a requested stop ID does not exist in the dataset."""


class ProviderError(Exception):
    """Raised when a transit data provider encounters a recoverable failure."""

    def __init__(self, message: str, *, reason: str = "live_api_error") -> None:
        super().__init__(message)
        self.reason = reason


class LiveDataUnavailableError(ProviderError):
    """Raised when the live provider responds cleanly but contains no usable arrivals."""

    def __init__(self, message: str = "No live arrival data available.") -> None:
        super().__init__(message, reason="no_live_data")


@runtime_checkable
class TransitDataProvider(Protocol):
    """Strategy contract implemented by StaticSQLiteProvider and LiveStrideProvider."""

    async def get_stop_arrivals(
        self,
        stop_id: str,
        now_dt: datetime,
        limit: int = 10,
    ) -> ArrivalsResult:
        """Fetch normalized upcoming arrivals for stop_id as of now_dt."""
        ...
