"""Shared spatial constants and distance helpers for the transit corridor."""

import math

EARTH_RADIUS_METERS = 6_371_000.0

# Holon / Rishon LeZion / Tel Aviv corridor bounds.
CORRIDOR_MIN_LAT = 31.90
CORRIDOR_MAX_LAT = 32.16
CORRIDOR_MIN_LON = 34.70
CORRIDOR_MAX_LON = 34.90


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    sin_dphi = math.sin(delta_phi / 2.0)
    sin_dlambda = math.sin(delta_lambda / 2.0)
    a = sin_dphi * sin_dphi + math.cos(phi1) * math.cos(phi2) * sin_dlambda * sin_dlambda
    return 2.0 * EARTH_RADIUS_METERS * math.asin(math.sqrt(min(1.0, a)))


def is_in_corridor(lat: float, lon: float) -> bool:
    """Return True if (lat, lon) lies within the supported transit corridor."""
    return (
        CORRIDOR_MIN_LAT <= lat <= CORRIDOR_MAX_LAT
        and CORRIDOR_MIN_LON <= lon <= CORRIDOR_MAX_LON
    )
