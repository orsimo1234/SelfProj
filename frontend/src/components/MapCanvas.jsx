import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedStopName } from "../services/api";

const DEFAULT_CENTER = [32.025, 34.785];
const DEFAULT_ZOOM = 14;
const OSM_TILE_URL = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

export default function MapCanvas({
  center = DEFAULT_CENTER,
  zoom = DEFAULT_ZOOM,
  stops = [],
  selectedStop = null,
  activeRoute = null,
  activeDirectionIndex = 0,
  focusTarget = null,
  onViewportChange,
  onSelectStop,
}) {
  const { lang, isRtl, t } = useI18n();
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const zoomControlRef = useRef(null);
  const stopsLayerRef = useRef(null);
  const routeLayerRef = useRef(null);
  const viewportCallbackRef = useRef(onViewportChange);
  const selectStopCallbackRef = useRef(onSelectStop);

  useEffect(() => {
    viewportCallbackRef.current = onViewportChange;
  }, [onViewportChange]);

  useEffect(() => {
    selectStopCallbackRef.current = onSelectStop;
  }, [onSelectStop]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return undefined;
    }

    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: false,
      preferCanvas: true,
    });

    L.tileLayer(OSM_TILE_URL, {
      maxZoom: 19,
      attribution: OSM_ATTRIBUTION,
    }).addTo(map);

    zoomControlRef.current = L.control.zoom({ position: isRtl ? "bottomleft" : "bottomright" }).addTo(map);

    routeLayerRef.current = L.layerGroup().addTo(map);
    stopsLayerRef.current = L.layerGroup().addTo(map);

    const emitViewport = () => {
      if (!viewportCallbackRef.current) {
        return;
      }
      const bounds = map.getBounds();
      viewportCallbackRef.current({
        minLat: bounds.getSouth(),
        maxLat: bounds.getNorth(),
        minLon: bounds.getWest(),
        maxLon: bounds.getEast(),
        zoom: map.getZoom(),
      });
    };

    map.on("moveend zoomend", emitViewport);
    mapRef.current = map;
    emitViewport();

    const handleResize = () => {
      map.invalidateSize();
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      map.off("moveend zoomend", emitViewport);
      map.remove();
      mapRef.current = null;
      zoomControlRef.current = null;
      routeLayerRef.current = null;
      stopsLayerRef.current = null;
    };
    // Initialize map once; subsequent updates run in dedicated effects.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const zoomControl = zoomControlRef.current;
    if (!zoomControl) {
      return;
    }
    zoomControl.setPosition(isRtl ? "bottomleft" : "bottomright");
  }, [isRtl]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusTarget) {
      return;
    }
    const targetZoom = typeof focusTarget.zoom === "number" ? focusTarget.zoom : Math.max(map.getZoom(), 15);
    map.flyTo([focusTarget.lat, focusTarget.lon], targetZoom, { duration: 0.45 });
  }, [focusTarget]);

  useEffect(() => {
    const map = mapRef.current;
    const layer = routeLayerRef.current;
    if (!map || !layer) {
      return;
    }
    layer.clearLayers();

    if (!activeRoute) {
      return;
    }

    const directions = activeRoute.directions || [];
    const activeDir = directions[activeDirectionIndex] || directions[0];
    const coords = activeDir?.polyline?.length ? activeDir.polyline : activeRoute.polyline || [];
    if (!coords.length) {
      return;
    }

    const color = `#${(activeRoute.route?.route_color || "2563EB").replace("#", "")}`;
    const polyline = L.polyline(coords, {
      color,
      weight: 5,
      opacity: 0.9,
      lineJoin: "round",
      lineCap: "round",
    }).addTo(layer);

    (activeDir?.stops || []).forEach((stop) => {
      const dot = L.circleMarker([stop.stop_lat, stop.stop_lon], {
        radius: 5,
        color,
        weight: 2.5,
        fillColor: "#FFFFFF",
        fillOpacity: 1,
      });
      dot.bindTooltip(getLocalizedStopName(stop, lang), { direction: "top", offset: [0, -6] });
      dot.on("click", () => {
        if (selectStopCallbackRef.current) {
          selectStopCallbackRef.current(stop);
        }
      });
      dot.addTo(layer);
    });

    const bounds = polyline.getBounds();
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [56, 56], maxZoom: 15 });
    }
  }, [activeRoute, activeDirectionIndex, lang]);

  useEffect(() => {
    const layer = stopsLayerRef.current;
    if (!layer) {
      return;
    }
    layer.clearLayers();

    // Ensure a stop chosen from Search/Favorites/Planner stays highlighted even outside current viewport fetch.
    const renderedStops =
      selectedStop && !stops.some((stop) => stop.stop_id === selectedStop.stop_id)
        ? [...stops, selectedStop]
        : stops;

    renderedStops.forEach((stop) => {
      const isSelected = Boolean(selectedStop && stop.stop_id === selectedStop.stop_id);
      const marker = L.circleMarker([stop.stop_lat, stop.stop_lon], {
        radius: isSelected ? 9 : 6,
        color: isSelected ? "#1D4ED8" : "#FFFFFF",
        weight: isSelected ? 3 : 2,
        fillColor: isSelected ? "#F59E0B" : "#2563EB",
        fillOpacity: 0.95,
      });

      const label = getLocalizedStopName(stop, lang);
      const codeSuffix = stop.stop_code ? ` (${stop.stop_code})` : "";
      marker.bindTooltip(`${label}${codeSuffix}`, {
        direction: "top",
        offset: [0, -8],
      });

      marker.on("click", () => {
        if (selectStopCallbackRef.current) {
          selectStopCallbackRef.current(stop);
        }
      });

      marker.addTo(layer);
    });
  }, [stops, selectedStop, lang]);

  return (
    <div
      ref={containerRef}
      className="h-dvh w-full bg-slate-200"
      aria-label={t("mapAria")}
    />
  );
}
