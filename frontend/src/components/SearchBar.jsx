import { useEffect, useRef, useState } from "react";
import { Bus, Loader2, MapPin, Navigation, Search, X } from "lucide-react";
import { useDebounce } from "../hooks/useDebounce";
import { useI18n } from "../i18n/I18nContext";
import {
  getLocalizedPlaceName,
  getLocalizedRouteName,
  getLocalizedStopName,
  searchTransit,
} from "../services/api";

export default function SearchBar({ onSelectStop, onSelectRoute, onSelectPlace }) {
  const { lang, t } = useI18n();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState({ stops: [], routes: [], places: [] });
  const containerRef = useRef(null);
  const suppressNextSearchRef = useRef(false);
  const debouncedQuery = useDebounce(query.trim(), 250);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  useEffect(() => {
    if (!debouncedQuery) {
      setResults({ stops: [], routes: [], places: [] });
      setLoading(false);
      setError(null);
      return undefined;
    }

    if (suppressNextSearchRef.current) {
      suppressNextSearchRef.current = false;
      return undefined;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    searchTransit(debouncedQuery, 12, controller.signal)
      .then((payload) => {
        setResults({
          stops: Array.isArray(payload.stops) ? payload.stops : [],
          routes: Array.isArray(payload.routes) ? payload.routes : [],
          places: Array.isArray(payload.places) ? payload.places : [],
        });
        setLoading(false);
      })
      .catch((err) => {
        if (err.name === "AbortError") {
          return;
        }
        setError(err.message || t("searchError"));
        setLoading(false);
      });

    return () => controller.abort();
  }, [debouncedQuery, t]);

  const handleClear = () => {
    setQuery("");
    setResults({ stops: [], routes: [], places: [] });
    setError(null);
    setOpen(false);
  };

  const handlePickStop = (stop) => {
    suppressNextSearchRef.current = true;
    setOpen(false);
    setQuery(getLocalizedStopName(stop, lang));
    onSelectStop?.(stop);
  };

  const handlePickRoute = (route) => {
    suppressNextSearchRef.current = true;
    setOpen(false);
    setQuery(route.route_short_name);
    onSelectRoute?.(route);
  };

  const handlePickPlace = (place) => {
    suppressNextSearchRef.current = true;
    setOpen(false);
    setQuery(getLocalizedPlaceName(place, lang));
    onSelectPlace?.(place);
  };

  const showDropdown = open && query.trim().length > 0;
  const hasResults =
    results.places.length > 0 || results.stops.length > 0 || results.routes.length > 0;

  return (
    <div ref={containerRef} className="relative">
      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 focus-within:border-blue-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-blue-100">
        <Search className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
        <input
          type="search"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              setOpen(false);
            }
          }}
          placeholder={t("searchPlaceholder")}
          aria-label={t("searchPlaceholder")}
          className="w-full bg-transparent text-start text-sm text-slate-800 placeholder:text-slate-500 focus:outline-none"
        />
        {loading ? (
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-blue-600" aria-hidden="true" />
        ) : query ? (
          <button
            type="button"
            onClick={handleClear}
            aria-label={t("clearSearch")}
            className="rounded-full p-0.5 text-slate-600 transition hover:bg-slate-200 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : (
          <Bus className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
        )}
      </div>

      {showDropdown && (
        <div
          className="mt-2 max-h-[min(22rem,55dvh)] overflow-y-auto overscroll-contain rounded-xl border border-slate-200 bg-white shadow-sm"
          role="listbox"
        >
          {loading && !hasResults && (
            <p className="px-4 py-3 text-start text-xs text-slate-500">{t("searching")}</p>
          )}

          {error && (
            <p className="px-4 py-3 text-start text-xs text-rose-600">{t("searchError")}</p>
          )}

          {!loading && !error && !hasResults && (
            <p className="px-4 py-3 text-start text-xs text-slate-500">{t("noSearchResults")}</p>
          )}

          {results.places.length > 0 && (
            <div className="border-b border-slate-100 p-2">
              <p className="px-2 pb-1 text-start text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                {t("placesSection")}
              </p>
              {results.places.map((place) => (
                <button
                  key={place.place_id}
                  type="button"
                  onClick={() => handlePickPlace(place)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-start transition hover:bg-slate-50"
                >
                  <Navigation className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-800">
                      {getLocalizedPlaceName(place, lang)}
                    </p>
                    {place.address && (
                      <p className="truncate text-xs text-slate-500">{place.address}</p>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}

          {results.routes.length > 0 && (
            <div className="border-b border-slate-100 p-2">
              <p className="px-2 pb-1 text-start text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                {t("linesSection")}
              </p>
              {results.routes.map((route) => (
                <button
                  key={route.route_id}
                  type="button"
                  onClick={() => handlePickRoute(route)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-start transition hover:bg-slate-50"
                >
                  <span
                    className="inline-flex min-w-10 shrink-0 items-center justify-center rounded-md px-2 py-0.5 text-xs font-bold text-white"
                    style={{ backgroundColor: `#${(route.route_color || "2563EB").replace("#", "")}` }}
                  >
                    {route.route_short_name}
                  </span>
                  <span className="truncate text-sm text-slate-800">
                    {getLocalizedRouteName(route, lang)}
                  </span>
                </button>
              ))}
            </div>
          )}

          {results.stops.length > 0 && (
            <div className="p-2">
              <p className="px-2 pb-1 text-start text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                {t("stopsSection")}
              </p>
              {results.stops.map((stop) => (
                <button
                  key={stop.stop_id}
                  type="button"
                  onClick={() => handlePickStop(stop)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-start transition hover:bg-slate-50"
                >
                  <MapPin className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-800">
                      {getLocalizedStopName(stop, lang)}
                    </p>
                    {stop.stop_code && (
                      <p className="text-xs text-slate-500">
                        {t("stopCodeLabel")} {stop.stop_code}
                      </p>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
