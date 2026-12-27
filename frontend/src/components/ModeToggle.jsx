import { AlertTriangle, Database, Radio } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";

export default function ModeToggle({
  mode = "static",
  activeDataSource = "static",
  onChange,
}) {
  const { t } = useI18n();
  const isFallback = mode === "live" && activeDataSource === "fallback";
  const isLiveActive = mode === "live" && activeDataSource === "live";

  return (
    <div className="flex items-center gap-1.5">
      <div
        role="radiogroup"
        aria-label={t("dataModeLabel")}
        className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 p-0.5 text-[11px] font-semibold"
      >
        <button
          type="button"
          role="radio"
          aria-checked={mode === "static"}
          onClick={() => onChange?.("static")}
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
            mode === "static"
              ? "bg-white text-slate-900 shadow-sm"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          <Database className="h-3 w-3" aria-hidden="true" />
          <span>{t("modeStatic")}</span>
        </button>

        <button
          type="button"
          role="radio"
          aria-checked={mode === "live"}
          onClick={() => onChange?.("live")}
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
            mode === "live"
              ? "bg-white text-slate-900 shadow-sm"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          <Radio
            className={`h-3 w-3 ${
              isFallback
                ? "text-amber-600"
                : isLiveActive
                  ? "text-emerald-600"
                  : mode === "live"
                    ? "text-emerald-500"
                    : "text-slate-400"
            }`}
            aria-hidden="true"
          />
          <span>{t("modeLive")}</span>
        </button>
      </div>

      {isFallback && (
        <span
          className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800"
          title={t("sourceFallback")}
        >
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          <span>{t("badgeFallbackShort")}</span>
        </span>
      )}
    </div>
  );
}
