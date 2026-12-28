import { Globe, Route } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import ModeToggle from "./ModeToggle";
import SearchBar from "./SearchBar";

export default function FloatingHeader({
  dataMode,
  activeDataSource,
  onChangeDataMode,
  onOpenPlanner,
  onSelectStop,
  onSelectRoute,
  onSelectPlace,
}) {
  const { t, toggleLang } = useI18n();

  return (
    <header className="pointer-events-none fixed inset-x-3 top-3 z-[1100] md:inset-x-auto md:start-4 md:top-4 md:w-96">
      <div className="pointer-events-auto rounded-2xl border border-slate-200/90 bg-white/95 p-3 shadow-xl backdrop-blur-md">
        <SearchBar
          onSelectStop={onSelectStop}
          onSelectRoute={onSelectRoute}
          onSelectPlace={onSelectPlace}
        />

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
          <ModeToggle
            mode={dataMode}
            activeDataSource={activeDataSource}
            onChange={onChangeDataMode}
          />

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onOpenPlanner}
              className="inline-flex items-center gap-1.5 rounded-full bg-blue-600 px-3 py-1 text-xs font-semibold text-white transition hover:bg-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-1"
            >
              <Route className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("plannerButton")}</span>
            </button>

            <button
              type="button"
              onClick={toggleLang}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
              aria-label={t("toggleLangAria")}
            >
              <Globe className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
              <span>{t("switchLangLabel")}</span>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
