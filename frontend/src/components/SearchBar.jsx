import { useEffect, useRef, useState } from "react";
import { Bus, Loader2, MapPin, Search, X } from "lucide-react";
import { useDebounce } from "../hooks/useDebounce";
import { useI18n } from "../i18n/I18nContext";
import {
  getLocalizedRouteName,
  getLocalizedStopName,
  searchTransit,
} from "../services/api";

export default function SearchBar({ onSelectStop, onSelectRoute }) {
  const { lang, t } = useI18n();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState({ stops: [], routes: [] });
  const containerRef = useRef(null);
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
      setResults({ stops: [], routes: [] });
      setLoading(false);
      setError(null);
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
    setResults({ stops: [], routes: [] });
    setError(null);
    setOpen(false);
  };

  const handlePickStop = (stop) => {
    setOpen(false);
    setQuery(getLocalizedStopName(stop, lang));
    onSelectStop?.(stop);
  };

  const handlePickRoute = (route) => {
    setOpen(false);
    setQuery(route.route_short_name);
    onSelectRoute?.(route);
  };

  const showDropdown = open && query.trim().length > 0;
  const hasResults = results.stops.length > 0 || results.routes.length > 0;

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
          className="absolute inset-x-0 top-full z-[1100] mt-2 max-h-72 overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-xl"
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
