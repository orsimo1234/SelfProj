import { useCallback, useEffect, useRef, useState } from "react";
import { CORRIDOR_BOUNDS, isInsideCorridor } from "../utils/geo";

export { CORRIDOR_BOUNDS, isInsideCorridor };

/**
 * One-shot browser geolocation hook (no background watching/tracking).
 * Attempts a single non-blocking lookup on mount and exposes requestLocation()
 * for the floating Locate button and route planner.
 */
export function useUserLocation() {
  const [location, setLocation] = useState(null);
  const [status, setStatus] = useState("idle");
  const mountedRef = useRef(true);
  const requestIdRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const requestLocation = useCallback(({ onSuccess, onError } = {}) => {
    const reqId = ++requestIdRef.current;

    if (typeof navigator === "undefined" || !navigator.geolocation) {
      if (mountedRef.current) {
        setStatus("unavailable");
      }
      onError?.("unavailable");
      return;
    }

    if (mountedRef.current) {
      setStatus("locating");
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        if (!mountedRef.current || reqId !== requestIdRef.current) {
          return;
        }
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
        if (!mountedRef.current || reqId !== requestIdRef.current) {
          return;
        }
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
