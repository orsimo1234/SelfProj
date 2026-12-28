import { APP_CONFIG } from "../config";

async function requestJson(path, { signal } = {}) {
  const response = await fetch(`${APP_CONFIG.apiBaseUrl}${path}`, { signal });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload && typeof payload.detail === "string") {
        detail = payload.detail;
      }
    } catch {
      // Keep fallback message when response body is not JSON.
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

export function fetchHealth(signal) {
  return requestJson("/api/health", { signal });
}

export function fetchConfig(signal) {
  return requestJson("/api/config", { signal });
}

export function fetchViewportStops({ minLat, maxLat, minLon, maxLon, zoom, limit }, signal) {
  const params = new URLSearchParams({
    min_lat: String(minLat),
    max_lat: String(maxLat),
    min_lon: String(minLon),
    max_lon: String(maxLon),
    zoom: String(zoom),
    limit: String(limit),
  });
  return requestJson(`/api/stops?${params.toString()}`, { signal });
}

export function searchTransit(q, limit = 15, signal) {
  const params = new URLSearchParams({
    q: q.trim(),
    limit: String(limit),
  });
  return requestJson(`/api/search?${params.toString()}`, { signal });
}

export function fetchStopArrivals(stopId, { mode = "static", limit = 12 } = {}, signal) {
  const params = new URLSearchParams({
    mode,
    limit: String(limit),
  });
  return requestJson(`/api/stops/${encodeURIComponent(stopId)}/arrivals?${params.toString()}`, {
    signal,
  });
}

export function fetchRouteDetail(routeId, signal) {
  return requestJson(`/api/routes/${encodeURIComponent(routeId)}`, { signal });
}

export function fetchTripPlan(
  {
    originStopId,
    originLat,
    originLon,
    originName,
    destinationStopId,
    destinationLat,
    destinationLon,
    destinationName,
    departureTime,
    date,
  },
  signal
) {
  const params = new URLSearchParams();
  if (originStopId) {
    params.set("origin_stop_id", originStopId);
  } else if (originLat != null && originLon != null) {
    params.set("origin_lat", String(originLat));
    params.set("origin_lon", String(originLon));
    if (originName) {
      params.set("origin_name", originName);
    }
  }

  if (destinationStopId) {
    params.set("destination_stop_id", destinationStopId);
  } else if (destinationLat != null && destinationLon != null) {
    params.set("destination_lat", String(destinationLat));
    params.set("destination_lon", String(destinationLon));
    if (destinationName) {
      params.set("destination_name", destinationName);
    }
  }

  if (departureTime) {
    params.set("departure_time", departureTime);
  }
  if (date) {
    params.set("date", date);
  }
  return requestJson(`/api/plan?${params.toString()}`, { signal });
}

export function getLocalizedPlaceName(place, lang) {
  if (!place) {
    return "";
  }
  if (lang === "en" && place.name_en) {
    return place.name_en;
  }
  return place.name || place.name_en || place.address || "";
}

export function getLocalizedStopName(stop, lang) {
  if (!stop) {
    return "";
  }
  if (lang === "en" && stop.stop_name_en) {
    return stop.stop_name_en;
  }
  return stop.stop_name || stop.stop_name_en || stop.stop_id;
}

export function getLocalizedRouteName(route, lang) {
  if (!route) {
    return "";
  }
  if (lang === "en" && route.route_long_name_en) {
    return route.route_long_name_en;
  }
  return route.route_long_name || route.route_long_name_en || route.route_short_name;
}

export function getLocalizedHeadsign(item, lang) {
  if (!item) {
    return "";
  }
  if (lang === "en" && (item.trip_headsign_en || item.headsign_en)) {
    return item.trip_headsign_en || item.headsign_en;
  }
  return item.trip_headsign || item.headsign || item.trip_headsign_en || item.headsign_en || "";
}
