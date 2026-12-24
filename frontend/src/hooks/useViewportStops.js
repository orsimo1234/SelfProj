import { useEffect, useState } from "react";
import { fetchViewportStops } from "../services/api";
import { useDebounce } from "./useDebounce";

export function useViewportStops(
  viewport,
  { minStopZoom = 13, maxViewportStops = 150, debounceMs = 300 } = {}
) {
  const debouncedViewport = useDebounce(viewport, debounceMs);
  const [state, setState] = useState({
    stops: [],
    loading: false,
    error: null,
    zoomTooLow: false,
    truncated: false,
  });

  useEffect(() => {
    if (!debouncedViewport) {
      return undefined;
    }

    if (debouncedViewport.zoom < minStopZoom) {
      setState({
        stops: [],
        loading: false,
        error: null,
        zoomTooLow: true,
        truncated: false,
      });
      return undefined;
    }

    const controller = new AbortController();
    setState((prev) => ({ ...prev, loading: true, error: null, zoomTooLow: false }));

    fetchViewportStops(
      {
        ...debouncedViewport,
        limit: maxViewportStops,
      },
      controller.signal
    )
      .then((payload) => {
        setState({
          stops: Array.isArray(payload.stops) ? payload.stops : [],
          loading: false,
          error: null,
          zoomTooLow: Boolean(payload.zoom_too_low),
          truncated: Boolean(payload.truncated),
        });
      })
      .catch((err) => {
        if (err.name === "AbortError") {
          return;
        }
        setState((prev) => ({
          ...prev,
          loading: false,
          error: err.message || "Failed to load stops",
        }));
      });

    return () => controller.abort();
  }, [debouncedViewport, minStopZoom, maxViewportStops]);

  return state;
}
