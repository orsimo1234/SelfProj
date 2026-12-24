import { useEffect, useState } from "react";
import FloatingHeader from "./components/FloatingHeader";
import MapCanvas from "./components/MapCanvas";
import ResponsivePanel from "./components/ResponsivePanel";
import { APP_CONFIG } from "./config";

const COPY = {
  he: {
    title: "Moovit Lite",
    subtitle: "מסדרון חולון / ראשון לציון / תל אביב",
    searchPlaceholder: "חיפוש תחנה, קוד תחנה או קו...",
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
    shellReadyTitle: "שלד המפה פעיל",
    shellReadyBody:
      "מפת OpenStreetMap נטענה בהצלחה. בשלבים הבאים יתווספו סמני תחנות דינמיים, חיפוש, לוח הגעות ותכנון מסלול A→B.",
  },
  en: {
    title: "Moovit Lite",
    subtitle: "Holon / Rishon LeZion / Tel Aviv corridor",
    searchPlaceholder: "Search stop, stop code, or line...",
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
    shellReadyTitle: "Map shell ready",
    shellReadyBody:
      "OpenStreetMap tiles are active. Upcoming steps add debounced stop markers, search, arrivals board, and A→B route planning.",
  },
};

export default function App() {
  const [lang, setLang] = useState(APP_CONFIG.defaultLang);
  const [dataMode, setDataMode] = useState(APP_CONFIG.defaultDataMode);
  const [mapCenter, setMapCenter] = useState([32.025, 34.785]);
  const [mapZoom, setMapZoom] = useState(14);
  const [panelExpanded, setPanelExpanded] = useState(false);
  const [health, setHealth] = useState(null);
  const [hasError, setHasError] = useState(false);

  const labels = COPY[lang] || COPY.he;

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "he" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialStatus() {
      try {
        const [healthRes, configRes] = await Promise.all([
          fetch(`${APP_CONFIG.apiBaseUrl}/api/health`, { signal: controller.signal }),
          fetch(`${APP_CONFIG.apiBaseUrl}/api/config`, { signal: controller.signal }),
        ]);

        if (!healthRes.ok || !configRes.ok) {
          throw new Error("Backend request failed");
        }

        const [healthData, configData] = await Promise.all([
          healthRes.json(),
          configRes.json(),
        ]);

        setHealth(healthData);
        if (!import.meta.env.VITE_DEFAULT_LANG && configData.default_lang) {
          setLang(configData.default_lang === "en" ? "en" : "he");
        }
        if (configData.default_data_mode) {
          setDataMode(configData.default_data_mode === "live" ? "live" : "static");
        }
        if (Array.isArray(configData.default_center) && configData.default_center.length === 2) {
          setMapCenter(configData.default_center);
        }
        if (typeof configData.default_zoom === "number") {
          setMapZoom(configData.default_zoom);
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

  const handleToggleLang = () => {
    setLang((prev) => (prev === "he" ? "en" : "he"));
  };

  const handleToggleDataMode = () => {
    setDataMode((prev) => (prev === "static" ? "live" : "static"));
  };

  const handleOpenPlanner = () => {
    setPanelExpanded(true);
  };

  return (
    <div className="relative h-dvh w-screen overflow-hidden bg-slate-100">
      <MapCanvas center={mapCenter} zoom={mapZoom} />

      <FloatingHeader
        labels={labels}
        lang={lang}
        dataMode={dataMode}
        onToggleLang={handleToggleLang}
        onToggleDataMode={handleToggleDataMode}
        onOpenPlanner={handleOpenPlanner}
      />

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
