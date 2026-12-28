import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedPlaceName, getLocalizedStopName } from "../services/api";
import { formatShortTime, normalizeRouteColor } from "../utils/format";
import { DEFAULT_CENTER, DEFAULT_ZOOM } from "../utils/geo";

const OSM_TILE_URL = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

export default function MapCanvas({
  center = DEFAULT_CENTER,
  zoom = DEFAULT_ZOOM,
  stops = [],
  selectedStop = null,
  selectedPlace = null,
  userLocation = null,
  activeRoute = null,
  activeItinerary = null,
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
  const placeLayerRef = useRef(null);
  const userLayerRef = useRef(null);
  const routeLayerRef = useRef(null);
  const lastFittedKeyRef = useRef(null);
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
    placeLayerRef.current = L.layerGroup().addTo(map);
    userLayerRef.current = L.layerGroup().addTo(map);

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
      placeLayerRef.current = null;
      userLayerRef.current = null;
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

    if (activeItinerary?.legs?.length) {
      const boundsPoints = [];
      const transitLegs = activeItinerary.legs.filter((l) => l.type === "transit");
      const sameStopTransferIds = new Set();
      for (let i = 0; i < transitLegs.length - 1; i += 1) {
        if (transitLegs[i].to_stop.stop_id === transitLegs[i + 1].from_stop.stop_id) {
          sameStopTransferIds.add(transitLegs[i].to_stop.stop_id);
        }
      }

      activeItinerary.legs.forEach((leg, legIdx) => {
        const fromLatLon = [leg.from_stop.stop_lat, leg.from_stop.stop_lon];
        const toLatLon = [leg.to_stop.stop_lat, leg.to_stop.stop_lon];

        if (leg.type === "walk") {
          boundsPoints.push(fromLatLon, toLatLon);
          L.polyline([fromLatLon, toLatLon], {
            color: "#059669",
            weight: 4,
            opacity: 0.85,
            dashArray: "6, 8",
          }).addTo(layer);

          if (leg.from_stop.stop_id === "PLACE_ORIGIN") {
            const originPin = L.circleMarker(fromLatLon, {
              radius: 8,
              color: "#FFFFFF",
              weight: 3,
              fillColor: "#2563EB",
              fillOpacity: 1,
            });
            originPin.bindTooltip(getLocalizedStopName(leg.from_stop, lang), {
              direction: "top",
              offset: [0, -10],
            });
            originPin.addTo(layer);
          }

          if (leg.to_stop.stop_id === "PLACE_DEST") {
            const destPin = L.circleMarker(toLatLon, {
              radius: 9,
              color: "#065F46",
              weight: 3,
              fillColor: "#10B981",
              fillOpacity: 1,
            });
            destPin.bindTooltip(getLocalizedStopName(leg.to_stop, lang), {
              direction: "top",
              offset: [0, -10],
            });
            destPin.addTo(layer);
          }
        } else {
          const color = normalizeRouteColor(leg.route_color);
          const coords =
            Array.isArray(leg.polyline) && leg.polyline.length >= 2
              ? leg.polyline
              : [fromLatLon, toLatLon];
          coords.forEach((pt) => boundsPoints.push(pt));

          // White casing underneath improves contrast over colored roads and tiles.
          L.polyline(coords, {
            color: "#FFFFFF",
            weight: 8,
            opacity: 0.85,
            lineJoin: "round",
            lineCap: "round",
          }).addTo(layer);

          L.polyline(coords, {
            color,
            weight: 5,
            opacity: 0.95,
            lineJoin: "round",
            lineCap: "round",
          }).addTo(layer);

          const legStops = Array.isArray(leg.stops) ? leg.stops : [];
          legStops.slice(1, -1).forEach((stop) => {
            const midDot = L.circleMarker([stop.stop_lat, stop.stop_lon], {
              radius: 4.5,
              color,
              weight: 2,
              fillColor: "#FFFFFF",
              fillOpacity: 1,
            });
            const timeText = formatShortTime(stop.arrival_time || stop.departure_time);
            const stopLabel = getLocalizedStopName(stop, lang);
            midDot.bindTooltip(timeText ? `${stopLabel} · ${timeText}` : stopLabel, {
              direction: "top",
              offset: [0, -6],
            });
            midDot.addTo(layer);
          });

          const isBoardTransfer = sameStopTransferIds.has(leg.from_stop.stop_id) && legIdx > 0;
          const boardName = getLocalizedStopName(leg.from_stop, lang);
          const boardTime = formatShortTime(leg.departure_time);
          const boardDot = L.circleMarker(
            fromLatLon,
            isBoardTransfer
              ? {
                  radius: 9.5,
                  color: "#0F172A",
                  weight: 3,
                  fillColor: "#F59E0B",
                  fillOpacity: 1,
                }
              : {
                  radius: 8,
                  color,
                  weight: 3.5,
                  fillColor: "#FFFFFF",
                  fillOpacity: 1,
                }
          );
          const boardPrefix = isBoardTransfer ? t("transferStopLabel") : t("boardStopLabel");
          boardDot.bindTooltip(
            boardTime ? `${boardPrefix}: ${boardName} (${boardTime})` : `${boardPrefix}: ${boardName}`,
            {
              direction: "top",
              offset: [0, -10],
            }
          );
          boardDot.addTo(layer);

          const nextLeg = activeItinerary.legs[legIdx + 1];
          const drawnAsNextTransfer =
            nextLeg &&
            nextLeg.type === "transit" &&
            sameStopTransferIds.has(leg.to_stop.stop_id) &&
            nextLeg.from_stop.stop_id === leg.to_stop.stop_id;

          if (!drawnAsNextTransfer) {
            const alightName = getLocalizedStopName(leg.to_stop, lang);
            const alightTime = formatShortTime(leg.arrival_time);
            const alightDot = L.circleMarker(toLatLon, {
              radius: 8,
              color: "#FFFFFF",
              weight: 3,
              fillColor: color,
              fillOpacity: 1,
            });
            alightDot.bindTooltip(
              alightTime
                ? `${t("alightStopLabel")}: ${alightName} (${alightTime})`
                : `${t("alightStopLabel")}: ${alightName}`,
              {
                direction: "top",
                offset: [0, -10],
              }
            );
            alightDot.addTo(layer);
          }
        }
      });

      const itinKey = `itin:${activeItinerary.departure_time}:${activeItinerary.arrival_time}:${transitLegs.map((l) => l.trip_id).join("|")}`;
      if (lastFittedKeyRef.current !== itinKey && boundsPoints.length >= 2) {
        const bounds = L.latLngBounds(boundsPoints);
        if (bounds.isValid()) {
          map.fitBounds(bounds, { padding: [64, 64], maxZoom: 15 });
          lastFittedKeyRef.current = itinKey;
        }
      }
      return;
    }

    if (!activeRoute) {
      lastFittedKeyRef.current = null;
      return;
    }

    const directions = activeRoute.directions || [];
    const activeDir = directions[activeDirectionIndex] || directions[0];
    const coords = activeDir?.polyline?.length ? activeDir.polyline : activeRoute.polyline || [];
    if (!coords.length) {
      return;
    }

    const color = normalizeRouteColor(activeRoute.route?.route_color);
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

    const routeKey = `route:${activeRoute.route?.route_id}:${activeDirectionIndex}`;
    if (lastFittedKeyRef.current !== routeKey) {
      const bounds = polyline.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [56, 56], maxZoom: 15 });
        lastFittedKeyRef.current = routeKey;
      }
    }
  }, [activeRoute, activeItinerary, activeDirectionIndex, lang, t]);

  useEffect(() => {
    const layer = stopsLayerRef.current;
    if (!layer) {
      return;
    }
    layer.clearLayers();
    if (activeItinerary?.legs?.length) {
      return;
    }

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
  }, [stops, selectedStop, activeItinerary, lang]);

  useEffect(() => {
    const layer = placeLayerRef.current;
    if (!layer) {
      return;
    }
    layer.clearLayers();
    if (!selectedPlace) {
      return;
    }
    const marker = L.circleMarker([selectedPlace.lat, selectedPlace.lon], {
      radius: 10,
      color: "#065F46",
      weight: 3,
      fillColor: "#10B981",
      fillOpacity: 0.95,
    });
    marker.bindTooltip(getLocalizedPlaceName(selectedPlace, lang), {
      direction: "top",
      offset: [0, -10],
    });
    marker.addTo(layer);
  }, [selectedPlace, lang]);

  useEffect(() => {
    const layer = userLayerRef.current;
    if (!layer) {
      return;
    }
    layer.clearLayers();
    if (!userLocation || typeof userLocation.lat !== "number" || typeof userLocation.lon !== "number") {
      return;
    }
    L.circleMarker([userLocation.lat, userLocation.lon], {
      radius: 16,
      color: "#3B82F6",
      weight: 1,
      opacity: 0.35,
      fillColor: "#3B82F6",
      fillOpacity: 0.2,
      interactive: false,
    }).addTo(layer);

    const dot = L.circleMarker([userLocation.lat, userLocation.lon], {
      radius: 7,
      color: "#FFFFFF",
      weight: 3,
      fillColor: "#2563EB",
      fillOpacity: 1,
    });
    dot.bindTooltip(t("myLocation"), {
      direction: "top",
      offset: [0, -8],
    });
    dot.addTo(layer);
  }, [userLocation, t]);

  return (
    <div
      ref={containerRef}
      className="h-dvh w-full bg-slate-200"
      aria-label={t("mapAria")}
    />
  );
}
