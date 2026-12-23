const normalizeLang = (rawLang) => (rawLang === "en" ? "en" : "he");
const normalizeMode = (rawMode) => (rawMode === "live" ? "live" : "static");
const trimTrailingSlash = (url) => url.replace(/\/+$/, "");

export const APP_CONFIG = {
  apiBaseUrl: trimTrailingSlash(import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"),
  defaultLang: normalizeLang(import.meta.env.VITE_DEFAULT_LANG),
  defaultDataMode: normalizeMode(import.meta.env.VITE_DEFAULT_DATA_MODE),
};
