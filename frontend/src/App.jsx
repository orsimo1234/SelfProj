import { useEffect, useState } from "react";
import { APP_CONFIG } from "./config";

const COPY = {
  he: {
    title: "Moovit Lite",
    subtitle: "שלד מערכת תחבורה ציבורית — חולון / ראשון לציון / תל אביב",
    backendStatus: "סטטוס שרת",
    checking: "בודק חיבור...",
    connected: "מחובר",
    offline: "לא זמין",
    database: "מסד נתונים",
    defaultLang: "שפת ברירת מחדל",
    dataMode: "מצב נתונים",
  },
  en: {
    title: "Moovit Lite",
    subtitle: "Public transit app skeleton — Holon / Rishon LeZion / Tel Aviv",
    backendStatus: "Backend Status",
    checking: "Checking connection...",
    connected: "Connected",
    offline: "Unavailable",
    database: "Database",
    defaultLang: "Default Language",
    dataMode: "Data Mode",
  },
};

export default function App() {
  const [lang, setLang] = useState(APP_CONFIG.defaultLang);
  const [dataMode, setDataMode] = useState(APP_CONFIG.defaultDataMode);
  const [health, setHealth] = useState(null);
  const [hasError, setHasError] = useState(false);

  const t = COPY[lang] || COPY.he;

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

  return (
    <main className="min-h-dvh bg-slate-50 px-4 py-8 text-slate-900">
      <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <header className="border-b border-slate-100 pb-4 text-start">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{t.title}</h1>
          <p className="mt-1 text-sm text-slate-600">{t.subtitle}</p>
        </header>

        <section className="mt-5 space-y-3 text-start text-sm">
          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-2.5">
            <span className="font-medium text-slate-700">{t.backendStatus}</span>
            <span className="font-semibold text-slate-900">
              {health ? t.connected : hasError ? t.offline : t.checking}
            </span>
          </div>

          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-2.5">
            <span className="font-medium text-slate-700">{t.database}</span>
            <span className="font-mono text-xs text-slate-800">
              {health?.database ?? "—"}
            </span>
          </div>

          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-2.5">
            <span className="font-medium text-slate-700">{t.defaultLang}</span>
            <span className="font-mono text-xs uppercase text-slate-800">{lang}</span>
          </div>

          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-2.5">
            <span className="font-medium text-slate-700">{t.dataMode}</span>
            <span className="font-mono text-xs uppercase text-slate-800">{dataMode}</span>
          </div>
        </section>
      </div>
    </main>
  );
}
