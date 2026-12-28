import { useCallback, useEffect, useState } from "react";

export const CORRIDOR_BOUNDS = {
  minLat: 31.9,
  maxLat: 32.16,
  minLon: 34.7,
  maxLon: 34.9,
};

export function isInsideCorridor(lat, lon) {
  return (
    typeof lat === "number" &&
    typeof lon === "number" &&
    lat >= CORRIDOR_BOUNDS.minLat &&
    lat <= CORRIDOR_BOUNDS.maxLat &&
    lon >= CORRIDOR_BOUNDS.minLon &&
    lon <= CORRIDOR_BOUNDS.maxLon
  );
}

/**
 * One-shot browser geolocation hook (no background watching/tracking).
 * Attempts a single non-blocking lookup on mount and exposes requestLocation()
 * for the floating Locate button and route planner.
 */
export function useUserLocation() {
  const [location, setLocation] = useState(null);
  const [status, setStatus] = useState("idle");

  const requestLocation = useCallback(({ onSuccess, onError } = {}) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setStatus("unavailable");
      onError?.("unavailable");
      return;
    }

    setStatus("locating");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const nextLocation = {
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        setLocation(nextLocation);
        setStatus("ready");
        onSuccess?.(nextLocation);
      },
      (err) => {
        const nextStatus = err && err.code === 1 ? "denied" : "unavailable";
        setStatus(nextStatus);
        onError?.(nextStatus);
      },
      {
        enableHighAccuracy: true,
        timeout: 8000,
        maximumAge: 60000,
      }
    );
  }, []);

  useEffect(() => {
    requestLocation();
  }, [requestLocation]);

  return { location, status, requestLocation };
}
