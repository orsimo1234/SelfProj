import { useCallback, useEffect, useId, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  Clock,
  Loader2,
  LocateFixed,
  Search,
} from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import ErrorBanner from "./ErrorBanner";
import ItineraryCard from "./ItineraryCard";
import LoadingSkeleton from "./LoadingSkeleton";
import StopPicker from "./StopPicker";
import { fetchTripPlan, getLocalizedPlaceName } from "../services/api";
import {
  buildGpsEndpoint,
  buildMapCenterEndpoint,
  getEndpointKey,
  isPlaceEndpoint,
  toStopEndpoint,
} from "../utils/endpoints";
import { DEFAULT_CENTER } from "../utils/geo";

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

export default function RoutePlanner({
  initialOrigin = null,
  initialDestination = null,
  selectedStopFallback = null,
  userLocation = null,
  onRequestLocation,
  mapCenter = DEFAULT_CENTER,
  autoSearchNonce = 0,
  onFocusStop,
  onSelectItinerary,
  onSelectRouteById,
  onBack,
}) {
  const { lang, isRtl, t } = useI18n();
  const depTimeId = useId();
  const serviceDateId = useId();
  const mountedRef = useRef(true);
  const activeControllerRef = useRef(null);

  const [origin, setOrigin] = useState(() => {
    if (initialOrigin) {
      return toStopEndpoint(initialOrigin);
    }
    return userLocation ? buildGpsEndpoint(userLocation, t("myLocation")) : null;
  });
  const didAutoFillOriginRef = useRef(Boolean(initialOrigin || userLocation));
  const [destination, setDestination] = useState(() => toStopEndpoint(initialDestination));
  const [departureTime, setDepartureTime] = useState(getNowTimeHHMM);
  const [serviceDate, setServiceDate] = useState(getTodayIsoDate);
  const [plan, setPlan] = useState(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [expandedLegs, setExpandedLegs] = useState({});
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      activeControllerRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (initialOrigin) {
      didAutoFillOriginRef.current = true;
      setOrigin(toStopEndpoint(initialOrigin));
    }
  }, [initialOrigin]);

  useEffect(() => {
    if (!didAutoFillOriginRef.current && !initialOrigin && userLocation && !origin) {
      didAutoFillOriginRef.current = true;
      setOrigin(buildGpsEndpoint(userLocation, t("myLocation")));
    }
  }, [initialOrigin, origin, t, userLocation]);

  useEffect(() => {
    if (initialDestination) {
      setDestination(toStopEndpoint(initialDestination));
    }
  }, [initialDestination]);

  const executeSearch = useCallback(
    (origEndpoint, destEndpoint, depTime, svcDate) => {
      if (!origEndpoint || !destEndpoint) {
        setError(t("plannerSelectBoth"));
        return;
      }
      if (getEndpointKey(origEndpoint) === getEndpointKey(destEndpoint)) {
        setError(t("plannerSameStop"));
        return;
      }

      activeControllerRef.current?.abort();
      const controller = new AbortController();
      activeControllerRef.current = controller;

      setLoading(true);
      setError(null);

      const requestParams = {
        departureTime: depTime || undefined,
        date: svcDate || undefined,
      };

      if (isPlaceEndpoint(origEndpoint)) {
        requestParams.originLat = origEndpoint.lat;
        requestParams.originLon = origEndpoint.lon;
        requestParams.originName = getLocalizedPlaceName(origEndpoint, lang);
      } else {
        requestParams.originStopId = origEndpoint.stop_id;
      }

      if (isPlaceEndpoint(destEndpoint)) {
        requestParams.destinationLat = destEndpoint.lat;
        requestParams.destinationLon = destEndpoint.lon;
        requestParams.destinationName = getLocalizedPlaceName(destEndpoint, lang);
      } else {
        requestParams.destinationStopId = destEndpoint.stop_id;
      }

      fetchTripPlan(requestParams, controller.signal)
        .then((payload) => {
          if (!mountedRef.current || activeControllerRef.current !== controller) {
            return;
          }
          setPlan(payload);
          setSelectedIdx(0);
          setExpandedLegs({});
          setLoading(false);
          if (payload?.itineraries?.length > 0) {
            onSelectItinerary?.(payload.itineraries[0]);
          } else {
            onSelectItinerary?.(null);
          }
        })
        .catch((err) => {
          if (err.name === "AbortError" || !mountedRef.current || activeControllerRef.current !== controller) {
            return;
          }
          setError(err.message || t("plannerError"));
          setLoading(false);
        });
    },
    [lang, onSelectItinerary, t]
  );

  useEffect(() => {
    if (autoSearchNonce > 0 && initialOrigin && initialDestination) {
      const o = toStopEndpoint(initialOrigin);
      const d = toStopEndpoint(initialDestination);
      setOrigin(o);
      setDestination(d);
      executeSearch(o, d, departureTime, serviceDate);
    }
    // Only fire when parent explicitly increments autoSearchNonce.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoSearchNonce]);

  const handleUseMyLocation = () => {
    const applyGpsOrFallback = (loc) => {
      if (!mountedRef.current) {
        return;
      }
      didAutoFillOriginRef.current = true;
      if (loc) {
        setOrigin(buildGpsEndpoint(loc, t("myLocation")));
      } else if (userLocation) {
        setOrigin(buildGpsEndpoint(userLocation, t("myLocation")));
      } else {
        setOrigin(buildMapCenterEndpoint(mapCenter, t("mapCenterOrigin")));
      }
      setLocating(false);
    };

    if (typeof onRequestLocation === "function") {
      setLocating(true);
      onRequestLocation({
        onSuccess: (loc) => applyGpsOrFallback(loc),
        onError: () => applyGpsOrFallback(null),
      });
      return;
    }

    if (typeof navigator === "undefined" || !navigator.geolocation) {
      applyGpsOrFallback(null);
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => applyGpsOrFallback({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
      () => applyGpsOrFallback(null),
      { enableHighAccuracy: false, timeout: 4000 }
    );
  };

  const handleSwap = () => {
    activeControllerRef.current?.abort();
    setOrigin(destination);
    setDestination(origin);
    setPlan(null);
    setError(null);
    setLoading(false);
    onSelectItinerary?.(null);
  };

  const handleSearch = (event) => {
    event?.preventDefault?.();
    executeSearch(origin, destination, departureTime, serviceDate);
  };

  const handleToggleLeg = useCallback((legKey) => {
    setExpandedLegs((prev) => ({ ...prev, [legKey]: !prev[legKey] }));
  }, []);

  const BackIcon = isRtl ? ArrowRight : ArrowLeft;

  const locateButton = (
    <button
      type="button"
      onClick={handleUseMyLocation}
      disabled={locating}
      className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700 hover:underline disabled:opacity-60"
    >
      <LocateFixed className="h-3 w-3" aria-hidden="true" />
      <span>{locating ? t("locating") : t("myLocation")}</span>
    </button>
  );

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
              quickAction={locateButton}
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
            <label htmlFor={depTimeId} className="mb-1 block text-[11px] font-semibold text-slate-600">
              {t("departureTimeLabel")}
            </label>
            <input
              id={depTimeId}
              type="time"
              value={departureTime}
              onChange={(e) => setDepartureTime(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-800 focus:border-blue-400 focus:bg-white focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor={serviceDateId} className="mb-1 block text-[11px] font-semibold text-slate-600">
              {t("serviceDateLabel")}
            </label>
            <input
              id={serviceDateId}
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
          <Clock className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
          <span>{t("plannerNoResults")}</span>
        </div>
      )}

      {plan?.itineraries?.length > 0 && (
        <div className="space-y-2.5">
          {plan.itineraries.map((itinerary, idx) => (
            <ItineraryCard
              key={`${itinerary.departure_time}-${itinerary.arrival_time}-${idx}`}
              itinerary={itinerary}
              idx={idx}
              isSelected={idx === selectedIdx}
              isFastest={idx === 0 && plan.itineraries.length > 1}
              expandedLegs={expandedLegs}
              onSelect={() => {
                setSelectedIdx(idx);
                onSelectItinerary?.(itinerary);
              }}
              onToggleLeg={handleToggleLeg}
              onSelectRouteById={onSelectRouteById}
              onFocusStop={onFocusStop}
            />
          ))}
        </div>
      )}
    </div>
  );
}
