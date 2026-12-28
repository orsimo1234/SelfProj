import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  Clock,
  Footprints,
  Loader2,
  LocateFixed,
  MapPin,
  Navigation,
  Search,
} from "lucide-react";
import { useDebounce } from "../hooks/useDebounce";
import { useI18n } from "../i18n/I18nContext";
import ErrorBanner from "./ErrorBanner";
import LoadingSkeleton from "./LoadingSkeleton";
import {
  fetchTripPlan,
  getLocalizedPlaceName,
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

function isPlaceEndpoint(endpoint) {
  return Boolean(endpoint && endpoint.kind === "place");
}

function getEndpointLabel(endpoint, lang) {
  if (!endpoint) {
    return "";
  }
  return isPlaceEndpoint(endpoint)
    ? getLocalizedPlaceName(endpoint, lang)
    : getLocalizedStopName(endpoint, lang);
}

function getEndpointKey(endpoint) {
  if (!endpoint) {
    return null;
  }
  return isPlaceEndpoint(endpoint) ? `place:${endpoint.place_id}` : `stop:${endpoint.stop_id}`;
}

function toStopEndpoint(stop) {
  if (!stop) {
    return null;
  }
  return stop.kind ? stop : { ...stop, kind: "stop" };
}

function toPlaceEndpoint(place) {
  if (!place) {
    return null;
  }
  return place.kind ? place : { ...place, kind: "place" };
}

function StopPicker({
  label,
  placeholder,
  value,
  selectedStopFallback,
  quickAction,
  onSelect,
}) {
  const { lang, t } = useI18n();
  const [text, setText] = useState(() => getEndpointLabel(value, lang));
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState({ stops: [], places: [] });
  const [loading, setLoading] = useState(false);
  const debouncedText = useDebounce(text.trim(), 220);

  useEffect(() => {
    setText(getEndpointLabel(value, lang));
  }, [value, lang]);

  useEffect(() => {
    if (!open || !debouncedText) {
      setOptions({ stops: [], places: [] });
      setLoading(false);
      return undefined;
    }

    const controller = new AbortController();
    setLoading(true);
    searchTransit(debouncedText, 8, controller.signal)
      .then((payload) => {
        setOptions({
          stops: Array.isArray(payload.stops) ? payload.stops : [],
          places: Array.isArray(payload.places) ? payload.places : [],
        });
        setLoading(false);
      })
      .catch((err) => {
        if (err.name !== "AbortError") {
          setOptions({ stops: [], places: [] });
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [open, debouncedText]);

  const hasOptions = options.places.length > 0 || options.stops.length > 0;
  const fallbackEndpoint = toStopEndpoint(selectedStopFallback);

  return (
    <div className="relative">
      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
        <label className="text-[11px] font-semibold text-slate-600">{label}</label>
        <div className="flex items-center gap-2">
          {quickAction}
          {fallbackEndpoint && getEndpointKey(fallbackEndpoint) !== getEndpointKey(value) && (
            <button
              type="button"
              onClick={() => {
                onSelect(fallbackEndpoint);
                setOpen(false);
              }}
              className="text-[11px] font-medium text-blue-600 hover:underline"
            >
              {t("useSelectedStop")}
            </button>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 focus-within:border-blue-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-blue-100">
        {isPlaceEndpoint(value) ? (
          <Navigation className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
        ) : (
          <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-600" aria-hidden="true" />
        )}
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

      {open && hasOptions && (
        <div className="absolute inset-x-0 top-full z-[1050] mt-1 max-h-56 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
          {options.places.length > 0 && (
            <div className="mb-1 border-b border-slate-100 pb-1">
              <p className="px-2.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                {t("placesSection")}
              </p>
              {options.places.map((place) => (
                <button
                  key={place.place_id}
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onSelect(toPlaceEndpoint(place));
                    setOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs hover:bg-slate-50"
                >
                  <Navigation className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-slate-800">
                      {getLocalizedPlaceName(place, lang)}
                    </p>
                    {place.address && (
                      <p className="truncate text-[10px] text-slate-600">{place.address}</p>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}

          {options.stops.length > 0 && (
            <div>
              <p className="px-2.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                {t("stopsSection")}
              </p>
              {options.stops.map((stop) => (
                <button
                  key={stop.stop_id}
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onSelect(toStopEndpoint(stop));
                    setOpen(false);
                  }}
                  className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs hover:bg-slate-50"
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
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function RoutePlanner({
  initialOrigin = null,
  initialDestination = null,
  selectedStopFallback = null,
  userLocation = null,
  mapCenter = [32.025, 34.785],
  autoSearchNonce = 0,
  onFocusStop,
  onSelectItinerary,
  onSelectRouteById,
  onBack,
}) {
  const { lang, isRtl, t } = useI18n();
  const buildUserGpsOrigin = useCallback(
    (loc) =>
      toPlaceEndpoint({
        place_id: "USER_GPS",
        name: t("myLocation"),
        name_en: t("myLocation"),
        lat: loc.lat,
        lon: loc.lon,
      }),
    [t]
  );
  const [origin, setOrigin] = useState(() => {
    if (initialOrigin) {
      return toStopEndpoint(initialOrigin);
    }
    return userLocation ? buildUserGpsOrigin(userLocation) : null;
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
    if (initialOrigin) {
      didAutoFillOriginRef.current = true;
      setOrigin(toStopEndpoint(initialOrigin));
    }
  }, [initialOrigin]);

  useEffect(() => {
    if (!didAutoFillOriginRef.current && !initialOrigin && userLocation && !origin) {
      didAutoFillOriginRef.current = true;
      setOrigin(buildUserGpsOrigin(userLocation));
    }
  }, [buildUserGpsOrigin, initialOrigin, origin, userLocation]);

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

      const controller = new AbortController();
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
          if (err.name === "AbortError") {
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
    const fallbackToMapCenter = () => {
      if (userLocation) {
        didAutoFillOriginRef.current = true;
        setOrigin(buildUserGpsOrigin(userLocation));
        setLocating(false);
        return;
      }
      didAutoFillOriginRef.current = true;
      setOrigin(
        toPlaceEndpoint({
          place_id: "MAP_CENTER",
          name: t("mapCenterOrigin"),
          name_en: t("mapCenterOrigin"),
          lat: mapCenter[0],
          lon: mapCenter[1],
        })
      );
      setLocating(false);
    };

    if (typeof navigator === "undefined" || !navigator.geolocation) {
      fallbackToMapCenter();
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        didAutoFillOriginRef.current = true;
        setOrigin(
          buildUserGpsOrigin({
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
          })
        );
        setLocating(false);
      },
      () => fallbackToMapCenter(),
      { enableHighAccuracy: false, timeout: 4000 }
    );
  };

  const handleSwap = () => {
    setOrigin(destination);
    setDestination(origin);
    setPlan(null);
    setError(null);
    onSelectItinerary?.(null);
  };

  const handleSearch = (event) => {
    event?.preventDefault?.();
    executeSearch(origin, destination, departureTime, serviceDate);
  };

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
          <Clock className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
          <span>{t("plannerNoResults")}</span>
        </div>
      )}

      {plan?.itineraries?.length > 0 && (
        <div className="space-y-2.5">
          {plan.itineraries.map((itinerary, idx) => {
            const isSelected = idx === selectedIdx;
            const walkMinutes = itinerary.legs.reduce(
              (sum, leg) => (leg.type === "walk" ? sum + (leg.duration_minutes || 0) : sum),
              0
            );
            return (
              <article
                key={`${itinerary.departure_time}-${itinerary.arrival_time}-${idx}`}
                onClick={() => {
                  setSelectedIdx(idx);
                  onSelectItinerary?.(itinerary);
                }}
                className={`cursor-pointer rounded-xl border bg-white p-3 shadow-sm transition ${
                  isSelected
                    ? "border-blue-500 ring-2 ring-blue-100"
                    : "border-slate-200 hover:border-blue-300"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                  <div className="flex items-center gap-1.5">
                    <div dir="ltr" className="font-mono text-sm font-bold text-slate-900">
                      {formatShortTime(itinerary.departure_time)} →{" "}
                      {formatShortTime(itinerary.arrival_time)}
                    </div>
                    {idx === 0 && plan.itineraries.length > 1 && (
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                        {t("fastestBadge")}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {walkMinutes > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                        <Footprints className="h-3 w-3" aria-hidden="true" />
                        <span>{t("totalWalkBadge", { n: walkMinutes })}</span>
                      </span>
                    )}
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
                      const isAccess = legIdx === 0;
                      const isEgress = legIdx === itinerary.legs.length - 1;
                      let walkText = t("walkLeg", {
                        m: leg.distance_meters,
                        n: leg.duration_minutes,
                      });
                      if (isAccess) {
                        walkText = t("walkToStop", {
                          stop: getLocalizedStopName(leg.to_stop, lang),
                          m: leg.distance_meters,
                          n: leg.duration_minutes,
                        });
                      } else if (isEgress) {
                        walkText = t("walkToDest", {
                          dest: getLocalizedStopName(leg.to_stop, lang),
                          m: leg.distance_meters,
                          n: leg.duration_minutes,
                        });
                      }
                      return (
                        <div
                          key={`walk-${legIdx}`}
                          className="flex items-start gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700"
                        >
                          <Footprints className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                          <span>{walkText}</span>
                        </div>
                      );
                    }

                    const color = `#${(leg.route_color || "2563EB").replace("#", "")}`;
                    const legKey = `${idx}-${leg.trip_id}-${legIdx}`;
                    const hasStops = Array.isArray(leg.stops) && leg.stops.length >= 2;
                    const isExpanded = Boolean(expandedLegs[legKey]);

                    return (
                      <div key={`transit-${leg.trip_id}-${legIdx}`} className="rounded-lg p-1.5">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectRouteById?.(leg.route_id);
                          }}
                          className="flex w-full items-start gap-2.5 rounded-lg p-1 text-start transition hover:bg-slate-50"
                        >
                          <span
                            className="mt-0.5 inline-flex min-w-10 shrink-0 items-center justify-center rounded-md px-2 py-0.5 text-xs font-bold text-white"
                            style={{ backgroundColor: color }}
                          >
                            {leg.route_short_name}
                          </span>
                          <div className="min-w-0 flex-1 text-xs">
                            <p className="font-semibold text-slate-800">
                              {t("boardAndAlight", {
                                from: getLocalizedStopName(leg.from_stop, lang),
                                to: getLocalizedStopName(leg.to_stop, lang),
                              })}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-600">
                              <span dir="ltr">
                                {formatShortTime(leg.departure_time)}–{formatShortTime(leg.arrival_time)}
                              </span>
                              {!hasStops && <> · {t("stopsLegCount", { n: leg.stops_count })}</>}
                            </p>
                          </div>
                        </button>

                        {hasStops && (
                          <div className="mt-0.5 ps-12">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setExpandedLegs((prev) => ({ ...prev, [legKey]: !prev[legKey] }));
                              }}
                              aria-expanded={isExpanded}
                              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-blue-700 transition hover:bg-blue-50"
                            >
                              {isExpanded ? (
                                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                              ) : (
                                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                              )}
                              <span>
                                {isExpanded
                                  ? t("hideLegStops")
                                  : t("showLegStops", { n: leg.stops_count })}
                              </span>
                            </button>

                            {isExpanded && (
                              <ol
                                className="ms-2 mt-1.5 space-y-1 border-s-2 ps-3"
                                style={{ borderColor: color }}
                              >
                                {leg.stops.map((stop, sIdx) => {
                                  const isEndpoint = sIdx === 0 || sIdx === leg.stops.length - 1;
                                  return (
                                    <li key={`${stop.stop_id}-${stop.stop_sequence}`}>
                                      <button
                                        type="button"
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setSelectedIdx(idx);
                                          onSelectItinerary?.(itinerary);
                                          onFocusStop?.(stop);
                                        }}
                                        className="flex w-full items-center justify-between gap-2 rounded px-1 py-0.5 text-start text-[11px] transition hover:bg-slate-100"
                                      >
                                        <span
                                          className={`truncate ${
                                            isEndpoint
                                              ? "font-semibold text-slate-900"
                                              : "text-slate-700"
                                          }`}
                                        >
                                          {getLocalizedStopName(stop, lang)}
                                        </span>
                                        <span dir="ltr" className="shrink-0 font-mono text-[10px] text-slate-600">
                                          {formatShortTime(stop.arrival_time || stop.departure_time)}
                                        </span>
                                      </button>
                                    </li>
                                  );
                                })}
                              </ol>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
