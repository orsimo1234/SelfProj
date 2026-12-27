import { Globe, Route } from "lucide-react";
import ModeToggle from "./ModeToggle";
import SearchBar from "./SearchBar";

export default function FloatingHeader({
  labels,
  lang,
  dataMode,
  activeDataSource,
  onToggleLang,
  onChangeDataMode,
  onOpenPlanner,
  onSelectStop,
  onSelectRoute,
}) {
  return (
    <header className="pointer-events-none fixed inset-x-3 top-3 z-[1000] md:inset-x-auto md:start-4 md:top-4 md:w-96">
      <div className="pointer-events-auto rounded-2xl border border-slate-200/90 bg-white/95 p-3 shadow-lg backdrop-blur-md">
        <SearchBar
          labels={labels}
          lang={lang}
          onSelectStop={onSelectStop}
          onSelectRoute={onSelectRoute}
        />

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
          <ModeToggle
            mode={dataMode}
            activeDataSource={activeDataSource}
            onChange={onChangeDataMode}
            labels={labels}
          />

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
