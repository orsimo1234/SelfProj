/**
 * Shared geographic constants and distance utilities for the transit corridor.
 */

export const DEFAULT_CENTER = [32.025, 34.785];
export const DEFAULT_ZOOM = 14;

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

export function haversineMeters(lat1, lon1, lat2, lon2) {
  const r = 6371000;
  const p1 = (lat1 * Math.PI) / 180;
  const p2 = (lat2 * Math.PI) / 180;
  const dp = ((lat2 - lat1) * Math.PI) / 180;
  const dl = ((lon2 - lon1) * Math.PI) / 180;
  const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * r * Math.asin(Math.sqrt(Math.min(1, a)));
}
