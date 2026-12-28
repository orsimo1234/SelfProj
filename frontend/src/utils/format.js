/**
 * Shared formatting and normalization helpers for time, route color, and language.
 */

export const DEFAULT_ROUTE_COLOR = "2563EB";

export function formatShortTime(gtfsTime) {
  if (!gtfsTime || typeof gtfsTime !== "string") {
    return "";
  }
  const parts = gtfsTime.split(":");
  if (parts.length < 2) {
    return gtfsTime;
  }
  return `${parts[0].padStart(2, "0")}:${parts[1].padStart(2, "0")}`;
}

export function normalizeRouteColor(color, fallback = DEFAULT_ROUTE_COLOR) {
  const cleaned = String(color || fallback).replace("#", "").trim();
  return `#${cleaned || fallback}`;
}

export function normalizeLang(rawLang) {
  return rawLang === "en" ? "en" : "he";
}
