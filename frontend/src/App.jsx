import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ZoomIn } from "lucide-react";
import FloatingHeader from "./components/FloatingHeader";
import MapCanvas from "./components/MapCanvas";
import ResponsivePanel from "./components/ResponsivePanel";
import { APP_CONFIG } from "./config";
import { useViewportStops } from "./hooks/useViewportStops";
import { fetchConfig, fetchHealth } from "./services/api";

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
  },
};

export default function App() {
  const [lang, setLang] = useState(APP_CONFIG.defaultLang);
  const [dataMode, setDataMode] = useState(APP_CONFIG.defaultDataMode);
  const [mapCenter] = useState([32.025, 34.785]);
  const [mapZoom] = useState(14);
  const [focusTarget, setFocusTarget] = useState(null);
  const [viewport, setViewport] = useState(null);
  const [selectedStop, setSelectedStop] = useState(null);
  const [selectedRoute, setSelectedRoute] = useState(null);
  const [minStopZoom, setMinStopZoom] = useState(13);
  const [maxViewportStops, setMaxViewportStops] = useState(150);
  const [panelExpanded, setPanelExpanded] = useState(false);
  const [health, setHealth] = useState(null);
  const [hasError, setHasError] = useState(false);

  const labels = COPY[lang] || COPY.he;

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
    return () => controller.abort();
  }, []);

  const handleViewportChange = useCallback((nextViewport) => {
    setViewport(nextViewport);
  }, []);

  const handleSelectStop = useCallback((stop) => {
    setSelectedStop(stop);
    setSelectedRoute(null);
    setFocusTarget({ lat: stop.stop_lat, lon: stop.stop_lon, zoom: 15, ts: Date.now() });
    setPanelExpanded(true);
  }, []);

  const handleSelectRoute = useCallback((route) => {
    setSelectedRoute(route);
    setSelectedStop(null);
    setPanelExpanded(true);
  }, []);

  return (
    <div className="relative h-dvh w-screen overflow-hidden bg-slate-100">
      <MapCanvas
        center={mapCenter}
        zoom={mapZoom}
        stops={viewportStops}
        selectedStopId={selectedStop?.stop_id ?? null}
        lang={lang}
        focusTarget={focusTarget}
        onViewportChange={handleViewportChange}
        onSelectStop={handleSelectStop}
      />

      <FloatingHeader
        labels={labels}
        lang={lang}
        dataMode={dataMode}
        onToggleLang={() => setLang((prev) => (prev === "he" ? "en" : "he"))}
        onToggleDataMode={() => setDataMode((prev) => (prev === "static" ? "live" : "static"))}
        onOpenPlanner={() => setPanelExpanded(true)}
        onSelectStop={handleSelectStop}
        onSelectRoute={handleSelectRoute}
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
        health={health}
        hasError={hasError}
        dataMode={dataMode}
      />
    </div>
  );
}
