import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  Clock,
  Footprints,
  Loader2,
  MapPin,
  Search,
} from "lucide-react";
import { useDebounce } from "../hooks/useDebounce";
import { useI18n } from "../i18n/I18nContext";
import ErrorBanner from "./ErrorBanner";
import LoadingSkeleton from "./LoadingSkeleton";
import {
  fetchTripPlan,
  getLocalizedStopName,
  searchTransit,
} from "../services/api";

function formatShortTime(gtfsTime) {
  if (!gtfsTime || typeof gtfsTime !== "string") {
    return "";
  }
  const parts = gtfsTime.split(":");
  if (parts.length < 2) {
    return gtfsTime;
  }
  return `${parts[0].padStart(2, "0")}:${parts[1].padStart(2, "0")}`;
}

function getTodayIsoDate() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function getNowTimeHHMM() {
  const now = new Date();
  const h = String(now.getHours()).padStart(2, "0");
  const m = String(now.getMinutes()).padStart(2, "0");
  return `${h}:${m}`;
}

function StopPicker({
  label,
  placeholder,
  value,
  selectedStopFallback,
  onSelect,
}) {
  const { lang, t } = useI18n();
  const [text, setText] = useState(value ? getLocalizedStopName(value, lang) : "");
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState([]);
  const [loading, setLoading] = useState(false);
  const debouncedText = useDebounce(text.trim(), 220);

  useEffect(() => {
    setText(value ? getLocalizedStopName(value, lang) : "");
  }, [value, lang]);

  useEffect(() => {
    if (!open || !debouncedText) {
      setOptions([]);
      setLoading(false);
      return undefined;
    }

    const controller = new AbortController();
    setLoading(true);
    searchTransit(debouncedText, 8, controller.signal)
      .then((payload) => {
        setOptions(Array.isArray(payload.stops) ? payload.stops : []);
        setLoading(false);
      })
      .catch((err) => {
        if (err.name !== "AbortError") {
          setOptions([]);
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [open, debouncedText]);

  return (
    <div className="relative">
      <div className="mb-1 flex items-center justify-between gap-2">
        <label className="text-[11px] font-semibold text-slate-600">{label}</label>
        {selectedStopFallback && selectedStopFallback.stop_id !== value?.stop_id && (
          <button
            type="button"
            onClick={() => {
              onSelect(selectedStopFallback);
              setOpen(false);
            }}
            className="text-[11px] font-medium text-blue-600 hover:underline"
          >
            {t("useSelectedStop")}
          </button>
        )}
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 focus-within:border-blue-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-blue-100">
        <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-600" aria-hidden="true" />
        <input
          type="text"
          value={text}
          onFocus={() => setOpen(true)}
          onBlur={() => window.setTimeout(() => setOpen(false), 150)}
          onChange={(e) => {
            setText(e.target.value);
            if (value) {
              onSelect(null);
            }
            setOpen(true);
          }}
          placeholder={placeholder}
          className="w-full bg-transparent text-start text-sm text-slate-800 placeholder:text-slate-500 focus:outline-none"
        />
        {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" aria-hidden="true" />}
      </div>

      {open && options.length > 0 && (
        <ul className="absolute inset-x-0 top-full z-[1050] mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
          {options.map((stop) => (
            <li key={stop.stop_id}>
              <button
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  onSelect(stop);
                  setOpen(false);
                }}
                className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-start text-xs hover:bg-slate-50"
              >
                <span className="truncate font-medium text-slate-800">
                  {getLocalizedStopName(stop, lang)}
                </span>
                {stop.stop_code && (
                  <span className="shrink-0 font-mono text-[10px] text-slate-600">
                    {stop.stop_code}
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function RoutePlanner({
  initialOrigin = null,
  selectedStopFallback = null,
  onSelectRouteById,
  onBack,
}) {
  const { lang, isRtl, t } = useI18n();
  const [origin, setOrigin] = useState(initialOrigin);
  const [destination, setDestination] = useState(null);
  const [departureTime, setDepartureTime] = useState(getNowTimeHHMM);
  const [serviceDate, setServiceDate] = useState(getTodayIsoDate);
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (initialOrigin) {
      setOrigin(initialOrigin);
    }
  }, [initialOrigin]);

  const handleSwap = () => {
    setOrigin(destination);
    setDestination(origin);
    setPlan(null);
    setError(null);
  };

  const handleSearch = (event) => {
    event?.preventDefault?.();
    if (!origin || !destination) {
      setError(t("plannerSelectBoth"));
      return;
    }
    if (origin.stop_id === destination.stop_id) {
      setError(t("plannerSameStop"));
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchTripPlan(
      {
        originStopId: origin.stop_id,
        destinationStopId: destination.stop_id,
        departureTime: departureTime || undefined,
        date: serviceDate || undefined,
      },
      controller.signal
    )
      .then((payload) => {
        setPlan(payload);
        setLoading(false);
      })
      .catch((err) => {
        if (err.name === "AbortError") {
          return;
        }
        setError(err.message || t("plannerError"));
        setLoading(false);
      });
  };

  const BackIcon = isRtl ? ArrowRight : ArrowLeft;
  const arrowChar = isRtl ? "←" : "→";

  return (
    <div className="flex flex-col gap-3 text-start">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onBack}
          aria-label={t("back")}
          className="rounded-lg p-1 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
        >
          <BackIcon className="h-4 w-4" aria-hidden="true" />
        </button>
        <h2 className="text-base font-bold text-slate-900">{t("plannerTitle")}</h2>
      </div>

      <form onSubmit={handleSearch} className="space-y-2.5 rounded-xl border border-slate-200 bg-white p-3">
        <div className="flex items-end gap-2">
          <div className="flex-1 space-y-2.5">
            <StopPicker
              label={t("originLabel")}
              placeholder={t("originPlaceholder")}
              value={origin}
              selectedStopFallback={selectedStopFallback}
              onSelect={setOrigin}
            />
            <StopPicker
              label={t("destinationLabel")}
              placeholder={t("destinationPlaceholder")}
              value={destination}
              selectedStopFallback={selectedStopFallback}
              onSelect={setDestination}
            />
          </div>

          <button
            type="button"
            onClick={handleSwap}
            aria-label={t("swapStops")}
            className="mb-1 rounded-xl border border-slate-200 bg-slate-50 p-2 text-slate-600 transition hover:bg-slate-100"
          >
            <ArrowUpDown className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-[11px] font-semibold text-slate-600">
              {t("departureTimeLabel")}
            </label>
            <input
              type="time"
              value={departureTime}
              onChange={(e) => setDepartureTime(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-800 focus:border-blue-400 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-semibold text-slate-600">
              {t("serviceDateLabel")}
            </label>
            <input
              type="date"
              value={serviceDate}
              onChange={(e) => setServiceDate(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-800 focus:border-blue-400 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Search className="h-4 w-4" aria-hidden="true" />
          )}
          <span>{t("findRoutes")}</span>
        </button>
      </form>

      {error && (
        <ErrorBanner
          message={error}
          onRetry={origin && destination ? handleSearch : undefined}
          onDismiss={() => setError(null)}
        />
      )}

      {loading && <LoadingSkeleton rows={2} variant="card" />}

      {!loading && plan?.itineraries?.length === 0 && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-4 text-xs text-slate-600">
          <Clock className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
          <span>{t("plannerNoResults")}</span>
        </div>
      )}

      {plan?.itineraries?.length > 0 && (
        <div className="space-y-2.5">
          {plan.itineraries.map((itinerary, idx) => (
            <article
              key={`${itinerary.departure_time}-${itinerary.arrival_time}-${idx}`}
              className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm"
            >
              <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-2">
                <div dir="ltr" className="font-mono text-sm font-bold text-slate-900">
                  {formatShortTime(itinerary.departure_time)} →{" "}
                  {formatShortTime(itinerary.arrival_time)}
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                    {itinerary.transfers === 0 ? t("directTrip") : t("oneTransfer")}
                  </span>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-700">
                    {t("durationMin", { n: itinerary.total_minutes })}
                  </span>
                </div>
              </div>

              <div className="mt-2.5 space-y-2">
                {itinerary.legs.map((leg, legIdx) => {
                  if (leg.type === "walk") {
                    return (
                      <div
                        key={`walk-${legIdx}`}
                        className="flex items-center gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-600"
                      >
                        <Footprints className="h-3.5 w-3.5 shrink-0 text-slate-500" aria-hidden="true" />
                        <span>
                          {t("walkLeg", {
                            m: leg.distance_meters,
                            n: leg.duration_minutes,
                          })}
                        </span>
                      </div>
                    );
                  }

                  const color = `#${(leg.route_color || "2563EB").replace("#", "")}`;
                  return (
                    <button
                      key={`transit-${leg.trip_id}-${legIdx}`}
                      type="button"
                      onClick={() => onSelectRouteById?.(leg.route_id)}
                      className="flex w-full items-start gap-2.5 rounded-lg p-1.5 text-start transition hover:bg-slate-50"
                    >
                      <span
                        className="mt-0.5 inline-flex min-w-10 shrink-0 items-center justify-center rounded-md px-2 py-0.5 text-xs font-bold text-white"
                        style={{ backgroundColor: color }}
                      >
                        {leg.route_short_name}
                      </span>
                      <div className="min-w-0 flex-1 text-xs">
                        <p className="truncate font-semibold text-slate-800">
                          {getLocalizedStopName(leg.from_stop, lang)} {arrowChar}{" "}
                          {getLocalizedStopName(leg.to_stop, lang)}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-600">
                          <span dir="ltr">
                            {formatShortTime(leg.departure_time)}–{formatShortTime(leg.arrival_time)}
                          </span>{" "}
                          · {t("stopsLegCount", { n: leg.stops_count })}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
