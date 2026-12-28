import { getLocalizedPlaceName, getLocalizedStopName } from "../services/api";

export function isPlaceEndpoint(endpoint) {
  return Boolean(endpoint && endpoint.kind === "place");
}

export function toStopEndpoint(stop) {
  if (!stop) {
    return null;
  }
  return stop.kind ? stop : { ...stop, kind: "stop" };
}

export function toPlaceEndpoint(place) {
  if (!place) {
    return null;
  }
  return place.kind ? place : { ...place, kind: "place" };
}

export function buildGpsEndpoint(coords, label) {
  return toPlaceEndpoint({
    place_id: "USER_GPS",
    name: label,
    name_en: label,
    lat: coords.lat,
    lon: coords.lon,
  });
}

export function buildMapCenterEndpoint(centerLatLon, label) {
  return toPlaceEndpoint({
    place_id: "MAP_CENTER",
    name: label,
    name_en: label,
    lat: centerLatLon[0],
    lon: centerLatLon[1],
  });
}

export function getEndpointLabel(endpoint, lang) {
  if (!endpoint) {
    return "";
  }
  return isPlaceEndpoint(endpoint)
    ? getLocalizedPlaceName(endpoint, lang)
    : getLocalizedStopName(endpoint, lang);
}

export function getEndpointKey(endpoint) {
  if (!endpoint) {
    return null;
  }
  return isPlaceEndpoint(endpoint) ? `place:${endpoint.place_id}` : `stop:${endpoint.stop_id}`;
}
