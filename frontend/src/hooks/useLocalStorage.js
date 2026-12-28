import { useEffect, useState } from "react";

// Versioned keys per OpenSpec Assumption A6.
export const FAVORITES_STORAGE_KEY = "moovit_lite_favorites_v1";
export const RECENTS_STORAGE_KEY = "moovit_lite_recents_v1";
export const MAX_RECENT_SEARCHES = 8;

function readStorage(key, fallbackValue) {
  if (typeof window === "undefined" || !window.localStorage) {
    return fallbackValue;
  }
  try {
    const raw = window.localStorage.getItem(key);
    if (raw === null) {
      return fallbackValue;
    }
    const parsed = JSON.parse(raw);
    if (Array.isArray(fallbackValue) && !Array.isArray(parsed)) {
      return fallbackValue;
    }
    return parsed ?? fallbackValue;
  } catch {
    return fallbackValue;
  }
}

export function useLocalStorage(key, initialValue) {
  const [value, setValue] = useState(() => readStorage(key, initialValue));

  useEffect(() => {
    try {
      if (typeof window !== "undefined" && window.localStorage) {
        window.localStorage.setItem(key, JSON.stringify(value));
      }
    } catch {
      // Ignore quota / privacy-mode storage errors so UI remains usable.
    }
  }, [key, value]);

  return [value, setValue];
}
