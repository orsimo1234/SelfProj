import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const DEFAULT_CENTER = [32.025, 34.785];
const DEFAULT_ZOOM = 14;
const OSM_TILE_URL = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

export default function MapCanvas({
  center = DEFAULT_CENTER,
  zoom = DEFAULT_ZOOM,
  onViewportChange,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const viewportCallbackRef = useRef(onViewportChange);

  useEffect(() => {
    viewportCallbackRef.current = onViewportChange;
  }, [onViewportChange]);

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

    L.control.zoom({ position: "bottomright" }).addTo(map);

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

    return () => {
      map.off("moveend zoomend", emitViewport);
      map.remove();
      mapRef.current = null;
    };
    // Initialize map once; subsequent view updates run in the effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }
    const [lat, lon] = center;
    const current = map.getCenter();
    const moved =
      Math.abs(current.lat - lat) > 0.0005 ||
      Math.abs(current.lng - lon) > 0.0005 ||
      map.getZoom() !== zoom;
    if (moved) {
      map.setView([lat, lon], zoom, { animate: true });
    }
  }, [center, zoom]);

  return (
    <div
      ref={containerRef}
      className="h-dvh w-full bg-slate-200"
      aria-label="Transit map"
    />
  );
}
