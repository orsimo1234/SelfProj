import { Bus, Globe, Radio, Route, Search } from "lucide-react";

export default function FloatingHeader({
  labels,
  lang,
  dataMode,
  onToggleLang,
  onToggleDataMode,
  onOpenPlanner,
}) {
  return (
    <header className="pointer-events-none fixed inset-x-3 top-3 z-[1000] md:inset-x-auto md:start-4 md:top-4 md:w-96">
      <div className="pointer-events-auto rounded-2xl border border-slate-200/90 bg-white/95 p-3 shadow-lg backdrop-blur-md">
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <Search className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
          <input
            type="search"
            placeholder={labels.searchPlaceholder}
            aria-label={labels.searchPlaceholder}
            readOnly
            className="w-full bg-transparent text-start text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none"
          />
          <Bus className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
        </div>

        <div className="mt-2.5 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={onToggleDataMode}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-200"
          >
            <Radio
              className={`h-3.5 w-3.5 ${dataMode === "live" ? "text-emerald-600" : "text-slate-500"}`}
              aria-hidden="true"
            />
            <span>{dataMode === "live" ? labels.modeLive : labels.modeStatic}</span>
          </button>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onOpenPlanner}
              className="inline-flex items-center gap-1.5 rounded-full bg-blue-600 px-3 py-1 text-xs font-semibold text-white transition hover:bg-blue-700"
            >
              <Route className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{labels.plannerButton}</span>
            </button>

            <button
              type="button"
              onClick={onToggleLang}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
              aria-label={labels.toggleLangAria}
            >
              <Globe className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
              <span>{lang === "he" ? "EN" : "עב"}</span>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
