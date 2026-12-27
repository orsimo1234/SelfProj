import { useCallback, useEffect, useState } from "react";
import { AlertCircle, MapPin, Server, ZoomIn } from "lucide-react";
import ArrivalsBoard from "./components/ArrivalsBoard";
import FavoritesAndRecents from "./components/FavoritesAndRecents";
import FloatingHeader from "./components/FloatingHeader";
import MapCanvas from "./components/MapCanvas";
import ResponsivePanel from "./components/ResponsivePanel";
import RouteDetailView from "./components/RouteDetailView";
import RoutePlanner from "./components/RoutePlanner";
import { APP_CONFIG } from "./config";
import {
  FAVORITES_STORAGE_KEY,
  MAX_RECENT_SEARCHES,
  RECENTS_STORAGE_KEY,
  useLocalStorage,
} from "./hooks/useLocalStorage";
import { useViewportStops } from "./hooks/useViewportStops";
import { fetchConfig, fetchHealth, fetchRouteDetail } from "./services/api";

const COPY = {
  he: {
    title: "Moovit Lite",
    subtitle: "מסדרון חולון / ראשון לציון / תל אביב",
    searchPlaceholder: "חיפוש תחנה, קוד תחנה או קו...",
    clearSearch: "נקה חיפוש",
    searching: "מחפש...",
    searchError: "שגיאה בחיפוש",
    noSearchResults: "לא נמצאו תחנות או קווים מתאימים",
    stopsSection: "תחנות",
    linesSection: "קווים",
    stopCodeLabel: "קוד תחנה",
    modeStatic: "סטטי",
    modeLive: "חי",
    plannerButton: "מסלול",
    toggleLangAria: "החלפת שפה לאנגלית",
    expandPanel: "הצג פרטים",
    collapsePanel: "מזער",
    connected: "שרת מחובר",
    offline: "שרת לא זמין",
    checking: "מתחבר לשרת...",
    stopsCountLabel: "תחנות במסד",
    dataModeLabel: "מצב נתונים",
    shellReadyTitle: "בחרו תחנה על המפה",
    shellReadyBody:
      "לחצו על סמן תחנה על המפה כדי לצפות בלוחות זמנים, או השתמשו בחיפוש ובמתכנן המסלול.",
    zoomInHint: "התקרבו במפה להצגת תחנות",
    truncatedHint: "מוצגות עד 150 תחנות באזור זה",
    stopsError: "שגיאה בטעינת תחנות",
    back: "חזרה",
    close: "סגור",
    refresh: "רענן",
    sourceStatic: "לוח זמנים סטטי",
    sourceLive: "זמן אמת (Live API)",
    sourceFallback: "אין חיבור חי — מוצג לוח זמנים סטטי",
    badgeFallbackShort: "גיבוי",
    fallbackReason_live_api_timeout: "פסק זמן ב-API",
    fallbackReason_live_api_error: "שגיאה ב-API",
    fallbackReason_live_parse_error: "תגובה לא תקינה",
    fallbackReason_no_live_data: "אין נתונים חיים",
    fallbackReason_live_provider_not_configured: "ספק חי לא מוגדר",
    arrivalsError: "שגיאה בטעינת הגעות",
    noArrivals: "אין הגעות קרובות לתחנה זו",
    arrivingNow: "עכשיו",
    arrivingInMin: "בעוד {n} דק'",
    planFromHere: "תכנן מכאן",
    loadingRoute: "טוען מסלול קו...",
    routeError: "שגיאה בטעינת הקו",
    directionLabel: "כיוון",
    plannerTitle: "תכנון מסלול A→B",
    originLabel: "מוצא",
    originPlaceholder: "בחרו תחנת מוצא...",
    destinationLabel: "יעד",
    destinationPlaceholder: "בחרו תחנת יעד...",
    useSelectedStop: "השתמש בתחנה הנבחרת",
    swapStops: "החלף מוצא ויעד",
    departureTimeLabel: "שעת יציאה",
    serviceDateLabel: "תאריך",
    findRoutes: "חפש מסלולים",
    plannerSelectBoth: "נא לבחור תחנת מוצא ותחנת יעד",
    plannerSameStop: "תחנת המוצא והיעד חייבות להיות שונות",
    plannerError: "שגיאה בתכנון המסלול",
    plannerNoResults: "לא נמצאו מסלולים מתאימים (0 או 1 החלפות)",
    directTrip: "ישיר",
    oneTransfer: "החלפה אחת",
    durationMin: "{n} דק'",
    walkLeg: "הליכה {m} מ' (~{n} דק')",
    stopsLegCount: "{n} תחנות",
    favoritesTitle: "תחנות מועדפות",
    favoritesEmpty: "לחצו על סמל הכוכב בתחנה כדי לשמור אותה כאן לגישה מהירה.",
    addFavorite: "הוסף למועדפים",
    removeFavorite: "הסר ממועדפים",
    recentsTitle: "חיפושים אחרונים",
    recentsEmpty: "תחנות וקווים שבחרתם יופיעו כאן.",
    clearRecents: "נקה",
  },
  en: {
    title: "Moovit Lite",
    subtitle: "Holon / Rishon LeZion / Tel Aviv corridor",
    searchPlaceholder: "Search stop, stop code, or line...",
    clearSearch: "Clear search",
    searching: "Searching...",
    searchError: "Search failed",
    noSearchResults: "No matching stops or lines",
    stopsSection: "Stops",
    linesSection: "Lines",
    stopCodeLabel: "Stop code",
    modeStatic: "Static",
    modeLive: "Live",
    plannerButton: "Plan",
    toggleLangAria: "Switch language to Hebrew",
    expandPanel: "Show details",
    collapsePanel: "Collapse",
    connected: "Backend connected",
    offline: "Backend unavailable",
    checking: "Connecting...",
    stopsCountLabel: "Stops in DB",
    dataModeLabel: "Data mode",
    shellReadyTitle: "Pick a stop on the map",
    shellReadyBody:
      "Tap any stop marker on the map to inspect arrivals, or use search and the A→B trip planner.",
    zoomInHint: "Zoom in to view stops",
    truncatedHint: "Showing up to 150 stops in this area",
    stopsError: "Failed to load stops",
    back: "Back",
    close: "Close",
    refresh: "Refresh",
    sourceStatic: "Static Schedule",
    sourceLive: "Live API",
    sourceFallback: "Live Unavailable — Showing Static Schedule",
    badgeFallbackShort: "Fallback",
    fallbackReason_live_api_timeout: "API timeout",
    fallbackReason_live_api_error: "API error",
    fallbackReason_live_parse_error: "Malformed payload",
    fallbackReason_no_live_data: "No live data",
    fallbackReason_live_provider_not_configured: "Live provider unconfigured",
    arrivalsError: "Failed to load arrivals",
    noArrivals: "No upcoming arrivals for this stop",
    arrivingNow: "Now",
    arrivingInMin: "In {n} min",
    planFromHere: "Plan from here",
    loadingRoute: "Loading route...",
    routeError: "Failed to load route",
    directionLabel: "Direction",
    plannerTitle: "A→B Route Planner",
    originLabel: "Origin",
    originPlaceholder: "Pick origin stop...",
    destinationLabel: "Destination",
    destinationPlaceholder: "Pick destination stop...",
    useSelectedStop: "Use selected stop",
    swapStops: "Swap origin and destination",
    departureTimeLabel: "Departure time",
    serviceDateLabel: "Date",
    findRoutes: "Find routes",
    plannerSelectBoth: "Please select both origin and destination stops",
    plannerSameStop: "Origin and destination must be different",
    plannerError: "Failed to plan trip",
    plannerNoResults: "No 0- or 1-transfer itineraries found",
    directTrip: "Direct",
    oneTransfer: "1 transfer",
    durationMin: "{n} min",
    walkLeg: "Walk {m}m (~{n} min)",
    stopsLegCount: "{n} stops",
    favoritesTitle: "Favorite Stops",
    favoritesEmpty: "Tap the star on any stop to keep it here for 1-tap access.",
    addFavorite: "Add to favorites",
    removeFavorite: "Remove from favorites",
    recentsTitle: "Recent Searches",
    recentsEmpty: "Stops and lines you select will appear here.",
    clearRecents: "Clear",
  },
};

export default function App() {
  const [lang, setLang] = useState(APP_CONFIG.defaultLang);
  const [dataMode, setDataMode] = useState(APP_CONFIG.defaultDataMode);
  const [activeDataSource, setActiveDataSource] = useState(APP_CONFIG.defaultDataMode);
  const [mapCenter] = useState([32.025, 34.785]);
  const [mapZoom] = useState(14);
  const [focusTarget, setFocusTarget] = useState(null);
  const [viewport, setViewport] = useState(null);
  const [selectedStop, setSelectedStop] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [plannerOpen, setPlannerOpen] = useState(false);
  const [plannerOrigin, setPlannerOrigin] = useState(null);
  const [activeRoute, setActiveRoute] = useState(null);
  const [activeDirectionIndex, setActiveDirectionIndex] = useState(0);
  const [routeLoading, setRouteLoading] = useState(false);
  const [routeError, setRouteError] = useState(null);
  const [minStopZoom, setMinStopZoom] = useState(13);
  const [maxViewportStops, setMaxViewportStops] = useState(150);
  const [panelExpanded, setPanelExpanded] = useState(false);
  const [health, setHealth] = useState(null);
  const [hasError, setHasError] = useState(false);
  const [favorites, setFavorites] = useLocalStorage(FAVORITES_STORAGE_KEY, []);
  const [recents, setRecents] = useLocalStorage(RECENTS_STORAGE_KEY, []);

  const labels = COPY[lang] || COPY.he;
  const isConnected = Boolean(health && health.status === "ok");

  const {
    stops: viewportStops,
    error: stopsError,
    zoomTooLow,
    truncated,
  } = useViewportStops(viewport, { minStopZoom, maxViewportStops, debounceMs: 300 });

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "he" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialStatus() {
      try {
        const [healthData, configData] = await Promise.all([
          fetchHealth(controller.signal),
          fetchConfig(controller.signal),
        ]);

        setHealth(healthData);
        if (!import.meta.env.VITE_DEFAULT_LANG && configData.default_lang) {
          setLang(configData.default_lang === "en" ? "en" : "he");
        }
        if (configData.default_data_mode) {
          setDataMode(configData.default_data_mode === "live" ? "live" : "static");
        }
        if (typeof configData.min_stop_zoom === "number") {
          setMinStopZoom(configData.min_stop_zoom);
        }
        if (typeof configData.max_viewport_stops === "number") {
          setMaxViewportStops(configData.max_viewport_stops);
        }
        if (Array.isArray(configData.default_center) && configData.default_center.length === 2) {
          setFocusTarget({
            lat: configData.default_center[0],
            lon: configData.default_center[1],
            zoom: typeof configData.default_zoom === "number" ? configData.default_zoom : 14,
            ts: Date.now(),
          });
        }
        setHasError(false);
      } catch (err) {
        if (err.name !== "AbortError") {
          setHasError(true);
        }
      }
    }

    loadInitialStatus();
    const handleChangeDataMode = useCallback((nextMode) => {
    setDataMode(nextMode);
    if (nextMode === "static") {
      setActiveDataSource("static");
    }
  }, []);

  const handleDataSourceChange = useCallback(({ dataSource }) => {
    setActiveDataSource(dataSource);
  }, []);

  return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedRouteId) {
      setActiveRoute(null);
      setRouteError(null);
      setRouteLoading(false);
      return undefined;
    }

    const controller = new AbortController();
    setRouteLoading(true);
    setRouteError(null);

    fetchRouteDetail(selectedRouteId, controller.signal)
      .then((detail) => {
        setActiveRoute(detail);
        setActiveDirectionIndex(0);
        setRouteLoading(false);
      })
      .catch((err) => {
        if (err.name === "AbortError") {
          return;
        }
        setRouteError(err.message || labels.routeError);
        setRouteLoading(false);
      });

    const handleChangeDataMode = useCallback((nextMode) => {
    setDataMode(nextMode);
    if (nextMode === "static") {
      setActiveDataSource("static");
    }
  }, []);

  const handleDataSourceChange = useCallback(({ dataSource }) => {
    setActiveDataSource(dataSource);
  }, []);

  return () => controller.abort();
  }, [selectedRouteId, labels.routeError]);

  const handleViewportChange = useCallback((nextViewport) => {
    setViewport(nextViewport);
  }, []);

  const pushRecent = useCallback(
    (type, id, item) => {
      setRecents((prev) => {
        const current = Array.isArray(prev) ? prev : [];
        const filtered = current.filter((entry) => !(entry.type === type && entry.id === id));
        return [{ type, id, item }, ...filtered].slice(0, MAX_RECENT_SEARCHES);
      });
    },
    [setRecents]
  );

  const toggleFavorite = useCallback(
    (stop) => {
      setFavorites((prev) => {
        const current = Array.isArray(prev) ? prev : [];
        const exists = current.some((item) => item.stop_id === stop.stop_id);
        if (exists) {
          return current.filter((item) => item.stop_id !== stop.stop_id);
        }
        return [stop, ...current];
      });
    },
    [setFavorites]
  );

  const handleSelectStop = useCallback(
    (stop, { trackRecent = false } = {}) => {
      setSelectedStop(stop);
      setSelectedRouteId(null);
      setPlannerOpen(false);
      setFocusTarget({ lat: stop.stop_lat, lon: stop.stop_lon, zoom: 15, ts: Date.now() });
      setPanelExpanded(true);
      if (trackRecent) {
        pushRecent("stop", stop.stop_id, stop);
      }
    },
    [pushRecent]
  );

  const handleSelectRoute = useCallback(
    (route, { trackRecent = false } = {}) => {
      setSelectedRouteId(route.route_id);
      setSelectedStop(null);
      setPlannerOpen(false);
      setPanelExpanded(true);
      if (trackRecent) {
        pushRecent("route", route.route_id, route);
      }
    },
    [pushRecent]
  );

  const handleSelectRouteById = useCallback((routeId) => {
    setSelectedRouteId(routeId);
    setSelectedStop(null);
    setPlannerOpen(false);
    setPanelExpanded(true);
  }, []);

  const handleOpenPlanner = useCallback((originStop = null) => {
    if (originStop) {
      setPlannerOrigin(originStop);
    }
    setPlannerOpen(true);
    setSelectedRouteId(null);
    setPanelExpanded(true);
  }, []);

  const handleChangeDataMode = useCallback((nextMode) => {
    setDataMode(nextMode);
    if (nextMode === "static") {
      setActiveDataSource("static");
    }
  }, []);

  const handleDataSourceChange = useCallback(({ dataSource }) => {
    setActiveDataSource(dataSource);
  }, []);

  return (
    <div className="relative h-dvh w-screen overflow-hidden bg-slate-100">
      <MapCanvas
        center={mapCenter}
        zoom={mapZoom}
        stops={viewportStops}
        selectedStopId={selectedStop?.stop_id ?? null}
        activeRoute={activeRoute}
        activeDirectionIndex={activeDirectionIndex}
        lang={lang}
        focusTarget={focusTarget}
        onViewportChange={handleViewportChange}
        onSelectStop={handleSelectStop}
      />

      <FloatingHeader
        labels={labels}
        lang={lang}
        dataMode={dataMode}
        activeDataSource={selectedStop ? activeDataSource : dataMode}
        onToggleLang={() => setLang((prev) => (prev === "he" ? "en" : "he"))}
        onChangeDataMode={handleChangeDataMode}
        onOpenPlanner={() => handleOpenPlanner(selectedStop)}
        onSelectStop={(stop) => handleSelectStop(stop, { trackRecent: true })}
        onSelectRoute={(route) => handleSelectRoute(route, { trackRecent: true })}
      />

      {(zoomTooLow || truncated || stopsError) && (
        <div className="pointer-events-none fixed inset-x-0 top-32 z-[950] flex justify-center px-4 md:top-4">
          {zoomTooLow && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-white/95 px-3.5 py-1.5 text-xs font-medium text-blue-700 shadow-md backdrop-blur">
              <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{labels.zoomInHint}</span>
            </div>
          )}
          {!zoomTooLow && truncated && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50/95 px-3.5 py-1.5 text-xs font-medium text-amber-800 shadow-md backdrop-blur">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{labels.truncatedHint}</span>
            </div>
          )}
          {stopsError && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50/95 px-3.5 py-1.5 text-xs font-medium text-rose-700 shadow-md backdrop-blur">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{labels.stopsError}</span>
            </div>
          )}
        </div>
      )}

      <ResponsivePanel
        labels={labels}
        expanded={panelExpanded}
        onToggleExpand={() => setPanelExpanded((prev) => !prev)}
      >
        {plannerOpen ? (
          <RoutePlanner
            initialOrigin={plannerOrigin}
            selectedStopFallback={selectedStop}
            lang={lang}
            labels={labels}
            onSelectRouteById={handleSelectRouteById}
            onBack={() => setPlannerOpen(false)}
          />
        ) : selectedStop ? (
          <ArrivalsBoard
            stop={selectedStop}
            lang={lang}
            labels={labels}
            dataMode={dataMode}
            isFavorite={favorites.some((item) => item.stop_id === selectedStop.stop_id)}
            onToggleFavorite={toggleFavorite}
            onPlanFromStop={handleOpenPlanner}
            onSelectRouteById={handleSelectRouteById}
            onDataSourceChange={handleDataSourceChange}
            onBack={() => {
              setSelectedStop(null);
              setActiveDataSource(dataMode);
            }}
          />
        ) : selectedRouteId ? (
          <RouteDetailView
            routeDetail={activeRoute}
            loading={routeLoading}
            error={routeError}
            activeDirectionIndex={activeDirectionIndex}
            onChangeDirection={setActiveDirectionIndex}
            onSelectStop={handleSelectStop}
            onClose={() => setSelectedRouteId(null)}
            lang={lang}
            labels={labels}
          />
        ) : (
          <div className="text-start">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">{labels.title}</h1>
            <p className="mt-0.5 text-xs text-slate-600">{labels.subtitle}</p>

            <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
                  isConnected
                    ? "bg-emerald-50 text-emerald-700"
                    : hasError
                      ? "bg-rose-50 text-rose-700"
                      : "bg-slate-100 text-slate-600"
                }`}
              >
                <Server className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {isConnected
                    ? labels.connected
                    : hasError
                      ? labels.offline
                      : labels.checking}
                </span>
              </span>

              <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-1 font-medium text-blue-700">
                <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {labels.stopsCountLabel}: {health?.stops_count ?? "—"}
                </span>
              </span>
            </div>

            <FavoritesAndRecents
              favorites={favorites}
              recents={recents}
              lang={lang}
              labels={labels}
              onSelectStop={handleSelectStop}
              onSelectRoute={handleSelectRoute}
              onRemoveFavorite={toggleFavorite}
              onClearRecents={() => setRecents([])}
            />
          </div>
        )}
      </ResponsivePanel>
    </div>
  );
}
