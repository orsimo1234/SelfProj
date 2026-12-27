import { useCallback, useEffect, useState } from "react";
import { AlertCircle, MapPin, Server, ZoomIn } from "lucide-react";
import ArrivalsBoard from "./components/ArrivalsBoard";
import ErrorBanner from "./components/ErrorBanner";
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
import { useI18n } from "./i18n/I18nContext";
import { fetchConfig, fetchHealth, fetchRouteDetail } from "./services/api";

export default function App() {
  const { applyServerDefaultLang, t } = useI18n();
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
  const [routeRetryTick, setRouteRetryTick] = useState(0);
  const [bootstrapTick, setBootstrapTick] = useState(0);
  const [minStopZoom, setMinStopZoom] = useState(13);
  const [maxViewportStops, setMaxViewportStops] = useState(150);
  const [panelExpanded, setPanelExpanded] = useState(false);
  const [health, setHealth] = useState(null);
  const [hasError, setHasError] = useState(false);
  const [favorites, setFavorites] = useLocalStorage(FAVORITES_STORAGE_KEY, []);
  const [recents, setRecents] = useLocalStorage(RECENTS_STORAGE_KEY, []);

  const isConnected = Boolean(health && health.status === "ok");

  const {
    stops: viewportStops,
    error: stopsError,
    zoomTooLow,
    truncated,
  } = useViewportStops(viewport, { minStopZoom, maxViewportStops, debounceMs: 300 });

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialStatus() {
      try {
        const [healthData, configData] = await Promise.all([
          fetchHealth(controller.signal),
          fetchConfig(controller.signal),
        ]);

        setHealth(healthData);
        if (configData.default_lang) {
          applyServerDefaultLang(configData.default_lang);
        }
        if (configData.default_data_mode) {
          const mode = configData.default_data_mode === "live" ? "live" : "static";
          setDataMode(mode);
          setActiveDataSource(mode);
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
  }, [applyServerDefaultLang, bootstrapTick]);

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
        setRouteError(err.message || t("routeError"));
        setRouteLoading(false);
      });

    return () => controller.abort();
  }, [selectedRouteId, routeRetryTick, t]);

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
        selectedStop={selectedStop}
        activeRoute={activeRoute}
        activeDirectionIndex={activeDirectionIndex}
        focusTarget={focusTarget}
        onViewportChange={handleViewportChange}
        onSelectStop={handleSelectStop}
      />

      <FloatingHeader
        dataMode={dataMode}
        activeDataSource={selectedStop ? activeDataSource : dataMode}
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
              <span>{t("zoomInHint")}</span>
            </div>
          )}
          {!zoomTooLow && truncated && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50/95 px-3.5 py-1.5 text-xs font-medium text-amber-800 shadow-md backdrop-blur">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("truncatedHint")}</span>
            </div>
          )}
          {stopsError && (
            <div className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50/95 px-3.5 py-1.5 text-xs font-medium text-rose-700 shadow-md backdrop-blur">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("stopsError")}</span>
            </div>
          )}
        </div>
      )}

      <ResponsivePanel
        expanded={panelExpanded}
        onToggleExpand={() => setPanelExpanded((prev) => !prev)}
      >
        {plannerOpen ? (
          <RoutePlanner
            initialOrigin={plannerOrigin}
            selectedStopFallback={selectedStop}
            onSelectRouteById={handleSelectRouteById}
            onBack={() => setPlannerOpen(false)}
          />
        ) : selectedStop ? (
          <ArrivalsBoard
            stop={selectedStop}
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
            onRetry={() => setRouteRetryTick((tick) => tick + 1)}
            onClose={() => setSelectedRouteId(null)}
          />
        ) : (
          <div className="text-start">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">{t("title")}</h1>
            <p className="mt-0.5 text-xs text-slate-600">{t("subtitle")}</p>

            {hasError && (
              <ErrorBanner
                className="mt-3"
                message={t("bootstrapError")}
                onRetry={() => setBootstrapTick((tick) => tick + 1)}
              />
            )}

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
                  {isConnected ? t("connected") : hasError ? t("offline") : t("checking")}
                </span>
              </span>

              <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-1 font-medium text-blue-700">
                <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {t("stopsCountLabel")}: {health?.stops_count ?? "—"}
                </span>
              </span>
            </div>

            <FavoritesAndRecents
              favorites={favorites}
              recents={recents}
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
